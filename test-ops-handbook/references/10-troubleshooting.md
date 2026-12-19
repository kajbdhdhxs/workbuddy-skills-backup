# 10 · 线上排障：从"懵"到"10 分钟定位"的决策流

> 痛点：服务挂了/变慢，你第一反应是 `reboot` 或 `git revert`——治标不治本，下次还挂。排障的正确姿势是**分层定位**：从"现象"一路往下钻到"根因"，每步有可执行的检查命令和判定标准，而不是瞎试。

---

## 一、通用排障心法（先记住）

1. **先确认现象，再动手**：是"完全不可用"还是"部分慢"？是所有用户还是特定接口？现象定错，方向全错。
2. **从外到内、从整体到局部**：入口（网关/负载均衡）→ 应用 → 依赖（DB/缓存/下游）→ 主机资源。
3. **一次只改一个变量**：同时改了配置+代码+重启，事后不知道哪招管用。
4. **先止血再求根因**：先限流/回滚/重启恢复服务（保用户），再慢慢查为什么（保下次）。

---

## 二、决策流：按现象进对应分支

### 分支 A：服务完全起不来 / 一直重启
```
看日志：kubectl logs deploy/myapp  或  docker logs myapp
  ├─ 报 "address already in use"     → 端口被占：lsof -i:8080 找占用进程，换端口/杀掉
  ├─ 报 "ClassNotFound / ModuleNotFound" → 依赖没打包进镜像/漏装：检查 Dockerfile COPY/依赖安装
  ├─ 报 "connection refused (db)"    → 依赖没起/地址错：先 docker compose up db，核对连接串
  └─ OOMKilled (exit 137)            → 内存超限：见分支 D
```
K8s 特有：`kubectl describe pod <pod>` 看 Events（镜像拉取失败、探针失败、调度失败一目了然）；`CrashLoopBackOff` = 反复起反复挂，先看 logs 再 describe。

### 分支 B：响应慢 / 高延迟
```
先看饱和：top/htop（CPU）、free -h（内存）、df -h（磁盘）、iostat（IO）
  ├─ CPU 100%                      → 算不动：查是否死循环/正则灾难/同步阻塞；加机器或优化算法
  ├─ CPU 低但很慢                  → 在"等"：查 DB/下游
  │     ├─ 慢 SQL                  → 开慢查询日志，EXPLAIN 看是否缺索引
  │     ├─ 下游慢                  → 用 trace（见 08）定位是哪个调用；加超时+降级+熔断
  │     └─ 锁竞争                  → 线程 dump 看等什么锁（Java: jstack）
  └─ GC 频繁（Java）              → jstat -gcutil 看 Full GC 次数；调堆/查内存泄漏
```

### 分支 C：间歇性 500 / 错误率突增
```
看错误日志：grep ERROR 找异常栈
  ├─ NullPointerException/空指针   → 某边界没判空（如外部返回 null）：加防御+单测补边界
  ├─ Timeout                       → 下游慢/连接池满：见分支 B 下游部分
  ├─ 5xx 只在新版本                → 很可能发布引入：立刻回滚（见 09），再查 diff
  └─ 特定用户/参数才报错           → 数据问题：拿 trace_id 搜日志定位那条请求
```

### 分支 D：OOM / 内存暴涨
```
容器 OOMKilled → 调大 limits？治标。根治：
  ├─ 内存泄漏                     → 堆 dump（Java: jmap -dump）+ MAT 分析谁没释放
  ├─ 缓存无上限                   → 加 TTL/容量上限（Caffeine/Redis 设 maxSize+expire）
  └─ 一次加载过大对象             → 流式处理，别全量读进内存
主机层面：top 按 M 排序看哪个进程吃内存。
```

### 分支 E：K8s Pod 异常（汇总）
| 现象 | 第一步 | 常见原因 |
|---|---|---|
| `Pending` | `kubectl describe pod` | 资源不够调度 / 没匹配节点 / PVC 未绑定 |
| `ImagePullBackOff` | `describe` 看 Events | 镜像名错 / 没权限拉私有库 / tag 不存在 |
| `CrashLoopBackOff` | `logs` + `describe` | 启动报错 / 探针失败 / OOM |
| `Running` 但 `0/1 READY` | 查 readinessProbe | 探针路径错 / 应用没真就绪（如连不上 DB） |

---

## 三、趁手命令清单

- **连通性**：`curl -i http://host:port/health`、`telnet host 5432`、`nc -zv host 8080`
- **进程/资源**：`top`/`htop`、`ps aux | grep app`、`lsof -i:8080`、`free -h`、`df -h`
- **网络抓包（Linux）**：`tcpdump -i any port 8080 -w a.pcap`（Windows 用 Wireshark）
- **Java 专属**：`jps`（列进程）、`jstack <pid>`（线程栈，查死锁/卡点）、`jstat -gcutil <pid>`（GC）、`jmap -dump:format=b,file=h.hprof <pid>`（堆dump）
- **K8s**：`kubectl get pods -o wide`、`kubectl describe pod`、`kubectl logs -f`、`kubectl exec -it deploy/x -- sh`
- **Docker**：`docker ps`、`docker logs -f`、`docker stats`（实时资源）

---

## 四、事后复盘（Blameless Postmortem）

事故恢复后写一份**无指责复盘**：时间线（何时发现/止血/恢复）、影响面（多少用户/多久）、根因（5 Whys）、改进项（加监控/加探针/改迁移流程）。重点不是"谁写的 bug"，而是"我们的系统为什么允许这个 bug 凌晨上线还没人发现"——把教训变成监控和流程，才算真正排障完。

---

## 五、工程深度：排障速度 = 可观测性成熟度

注意上面每个分支的第一句都是"看日志 / 看指标 / 看 trace"——**没有可观测性，排障就是盲猜**。这就是为什么 `08-observability.md` 是排障的前提：trace_id 串起全链路、结构化日志能精准过滤、指标能先于用户发现问题。一个没有监控的服务出了事，你只能 `reboot`；一个有监控的服务，你能指着面板说"支付服务 p99 从 200ms 飙到 2s，根因是它连的 Redis 连接池满了"。前者是运维，后者是工程。
