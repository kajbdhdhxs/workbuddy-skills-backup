# 05 · Docker：把"我机器上是好的"变成过去式

> 痛点：你本地跑通的服务，同事拉下来报缺依赖、运维部署到生产报版本不对。"环境问题"消耗了后端开发一半的扯皮时间。Docker 的核心价值就一句：**把应用和它依赖的运行环境一起打包成镜像，到处跑都一样**。

---

## 一、最小可运行闭环（先跑起来）

写 `Dockerfile`（以 Python 为例）：
```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt   # 装依赖
COPY . .
CMD ["python", "app.py"]
```
构建并运行：
```bash
docker build -t myapp:1.0 .
docker run -p 8080:8080 myapp:1.0
```
**预期输出**：`docker ps` 看到容器 `Up`，浏览器开 `localhost:8080` 能响应 → 成功。
**踩坑**：`-t` 打标签一定要带版本号，**别用 `latest` 当正式镜像**（见下方反模式）。

---

## 二、多阶段构建（把镜像从 1GB 砍到 100MB）

编译型语言（Java/Go/Node）一定要多阶段——构建工具和最终运行时不该混在一起。

```dockerfile
# ---- 构建阶段 ----
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /src
COPY . .
RUN mvn -B package -DskipTests

# ---- 运行阶段 ----
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /src/target/app.jar app.jar
USER nonroot:nonroot          # 关键：别用 root 跑
EXPOSE 8080
HEALTHCHECK CMD curl -f http://localhost:8080/health || exit 1
ENTRYPOINT ["java","-jar","app.jar"]
```
**为什么**：构建阶段带整套 JDK/Maven，运行阶段只要 JRE → 镜像小、攻击面小、拉取快。

---

## 三、黄金规则（照做能避开 90% 坑）

1. **基础镜像挑小的**：`slim` / `alpine` / `distroless`，别用 `ubuntu` 全家桶。
2. **多阶段构建**：编译与运行分离（见上）。
3. **层顺序 = 变动频率倒序**：先 `COPY requirements.txt` + `RUN install`（缓存久），再 `COPY .`（常变放最后），否则每次改一行代码都重装依赖。
4. **`.dockerignore` 必须有**：排除 `.git`、`node_modules`、`target`、`venv`、`*.md`，否则构建上下文暴涨、还可能把本地 secrets 打进镜像。
5. **非 root 运行**：`USER nonroot`，容器被攻破也拿不到主机 root。
6. **加 HEALTHCHECK**：让编排系统知道"进程在但服务挂了"。
7. **CMD 用 exec 形式** `["python","app.py"]`（不是 shell 形式），这样进程能收到 SIGTERM 正常退出。
8. **ENTRYPOINT vs CMD**：`ENTRYPOINT` 定死主命令，`CMD` 给默认参数，方便 `docker run img --flag` 覆盖参数。

---

## 四、docker-compose：本地一键联调全家桶

```yaml
# docker-compose.yml
services:
  app:
    build: .
    ports: ["8080:8080"]
    environment:
      - SPRING_DATASOURCE_URL=jdbc:postgresql://db:5432/app
    depends_on: [db]
  db:
    image: postgres:16
    environment:
      - POSTGRES_PASSWORD=devpass
      - POSTGRES_DB=app
    volumes: ["pgdata:/var/lib/postgresql/data"]
  redis:
    image: redis:7
volumes:
  pgdata:
```
跑：`docker compose up -d` → 应用、数据库、缓存一起起。**踩坑**：`depends_on` 只保证"启动顺序"，不保证"DB 已就绪接受连接" → 应用要加重连/等待逻辑（或 `depends_on: { db: { condition: service_healthy } }`）。

---

## 五、反模式（生产事故来源）

- **用 `latest` 标签上线**：今天构建和三天后构建结果不同，回滚都不知道回哪个。→ 用语义化版本 + 镜像 digest。
- **把 secrets 写进 ENV / 镜像**：`docker history` 一眼看光。→ 用 secret 挂载 / 运行时注入。
- **镜像里跑 root + 开 22 端口**：被入侵直接横向移动。→ 非 root + 最小暴露。
- **一次性 `docker run` 手动起生产**：哪天机器重启服务就没了。→ 生产用 K8s / systemd / compose 的 `restart: unless-stopped` 至少保证自启。

---

## 六、工程深度：镜像也是"交付物"，要进 CI

镜像不该在你笔记本上手工 `build`。正确链路：代码 push → CI 构建镜像 → 推到镜像仓库（打 git commit / 版本标签）→ 生产从仓库拉。**镜像仓库 + 不可变标签**是回滚的命脉：出问题 `kubectl set image ... myapp=repo/myapp:1.0.3`（上一个好版本）秒级回退。没有这套，回滚只能靠"重新 build 一顿乱猜"。
