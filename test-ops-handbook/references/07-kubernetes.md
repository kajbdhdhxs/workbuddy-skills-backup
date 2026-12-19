# 07 · Kubernetes：当你需要"自动调度 + 自愈 + 扩缩容"

> 痛点：Docker 解决了"环境一致"，但谁来做"容器挂了自动拉起、流量大了自动加实例、一台机器宕机流量切走"？这就是 K8s（K8s）做的事。先说清楚：**单机跑一个服务用 docker compose 就够了，K8s 是给"多服务、多实例、要高可用"准备的**——别为了酷上 K8s，也别在微服务规模硬扛裸 Docker。

---

## 一、核心对象（先记这 6 个）

| 对象 | 是什么 | 类比 |
|---|---|---|
| **Pod** | 最小调度单位，含 1~n 个紧密耦合的容器 | "一个应用实例" |
| **Deployment** | 管理 Pod 副本数 + 滚动更新 | "我要几个实例、怎么升级" |
| **Service** | 稳定 IP/域名，把流量转发到背后 Pod | "负载均衡入口" |
| **Ingress** | 把外部 HTTP 流量按路径/域名路由进 Service | "网关/反向代理" |
| **ConfigMap** | 配置（非机密） | 配置文件 |
| **Secret** | 机密（密码/token），base64 | 密文配置 |

---

## 二、最小可运行 Deployment（带探针，生产必备）

```yaml
# app.yaml
apiVersion: apps/v1
kind: Deployment
metadata: { name: myapp }
spec:
  replicas: 3
  selector: { matchLabels: { app: myapp } }
  template:
    metadata: { labels: { app: myapp } }
    spec:
      containers:
        - name: myapp
          image: ghcr.io/you/myapp:1.0.3     # 用固定版本，别用 latest
          ports: [{ containerPort: 8080 }]
          resources:                          # 必须设限额！
            requests: { cpu: "100m", memory: "256Mi" }
            limits:   { cpu: "500m", memory: "512Mi" }
          readinessProbe:                    # 就绪：没就绪就不接流量
            httpGet: { path: /health, port: 8080 }
            initialDelaySeconds: 5
            periodSeconds: 10
          livenessProbe:                     # 存活：失败就重启
            httpGet: { path: /health, port: 8080 }
            periodSeconds: 15
---
apiVersion: v1
kind: Service
metadata: { name: myapp-svc }
spec:
  selector: { app: myapp }
  ports: [{ port: 80, targetPort: 8080 }]
```

部署：`kubectl apply -f app.yaml` → **预期输出**：`deployment.apps/myapp created`、`service/myapp-svc created`。
查状态：`kubectl get pods` 看到 3 个 `Running` 且 `READY 1/1` → 成功。
看日志：`kubectl logs -f deployment/myapp`。
进容器排错：`kubectl exec -it deploy/myapp -- sh`。

---

## 三、三类探针（最容易配错，务必分清）

- **livenessProbe（存活）**：失败 → K8s **重启**这个容器。用于"进程卡死但端口还开着"的场景。
- **readinessProbe（就绪）**：失败 → **暂时不把流量分给它**，但不重启。用于"启动中要加载模型/连 DB，还没好"。
- **startupProbe（启动）**：给慢启动应用一个更长宽限期，期间不触发 liveness。适合启动要 1 分钟的大服务。

**踩坑**：把 readiness 设成探测一个永远成功的 `/ping`，结果应用连不上 DB 却还在接流量 → 用户全报错。探针一定要探"真实就绪条件"（如能连上 DB 才就绪）。

---

## 四、滚动更新与回滚

```bash
kubectl set image deployment/myapp myapp=ghcr.io/you/myapp:1.0.4   # 滚动更新
kubectl rollout status deployment/myapp                            # 看进度
kubectl rollout undo deployment/myapp                             # 出问题秒回滚上一版
```
> `strategy: RollingUpdate` 默认逐批替换，零停机。**这就是前面 CI/CD 回滚的生产落地**。

---

## 五、HPA（按负载自动扩缩）

```bash
kubectl autoscale deployment myapp --cpu-percent=70 --min=3 --max=10
```
CPU 超 70% 自动加到最多 10 个副本；低了收回 3 个。前提是上面 `resources.requests` 设了，否则 HPA 没数据可算。

---

## 六、反模式（生产事故来源）

1. **不设 resources 限额**：一个 Pod 吃光节点内存，同节点其他服务全 OOM。→ 必设 requests/limits。
2. **用 `latest` 镜像**：节点重启拉到不同版本，行为不一致。→ 固定 tag + digest。
3. **没配探针**：Pod 起来了但服务没就绪，流量打进去全 5xx；或进程卡死没人重启。→ 双探针必配。
4. **Secret 当 ConfigMap 明文写**：密码进 git。→ 用 Secret，且 `kubectl get secret -o yaml` 也只是 base64（不是真加密，配合 RBAC/加密存储）。
5. **裸跑 Pod 不上 Deployment**：Pod 被调度走就没了，无副本无自愈。→ 永远用 Deployment 管。

---

## 七、工程深度：K8s 不是银弹

K8s 带来运维复杂度（要会排 `CrashLoopBackOff`、会看 `Events`、要管集群本身）。小项目 / 单服务用**托管容器服务**（如云厂商的容器实例 / Cloud Run / 轻量 K8s）更划算。只有当"实例数多、要灰度、要自愈、多环境一致"成为刚需，才值得全职养 K8s。别用复杂度换一个用不上的"高可用"。
