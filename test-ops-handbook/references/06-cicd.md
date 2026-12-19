# 06 · CI/CD：让"构建→测试→部署"自己跑

> 痛点：你每次上线都手动 `mvn package`、手动 scp 到服务器、手动重启——既慢又容易漏步骤，凌晨上线手一抖配错环境变量，全站挂到天亮。CI/CD 的本质：**把"怎么构建、怎么测、怎么部署"写成代码（pipeline as code），每次 push 自动且一致地执行**。

---

## 一、概念分清

- **CI（持续集成）**：代码合入主干前自动构建 + 跑测试，越早暴露冲突/bug 越好。
- **CD（持续交付/部署）**：CI 通过后自动打包、自动部署到预发；交付=可一键上生产，部署=自动上生产。
- **Pipeline**：一条流水线，分多个 stage 串起来。

---

## 二、GitHub Actions 最小闭环

`.github/workflows/ci.yml`：
```yaml
name: CI
on: [push]                      # 每次 push 触发
jobs:
  build-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with: { java-version: '21' }
      - run: mvn -B test                    # 跑测试（门禁）
      - run: mvn -B package -DskipTests     # 出 jar
```
**预期输出**：仓库 Actions 页显示绿色 ✅ `build-test` passed → 看到即成功。
**踩坑**：`on: [push]` 每次都跑，PR 还没 review 就烧算力 → 可用 `on: { pull_request: {}, push: { branches: [main] } }` 区分。

### 加上"构建镜像 + 部署"
```yaml
      - name: Build & push image
        run: |
          docker build -t ghcr.io/${{ github.repository }}:${{ github.sha }} .
          echo ${{ secrets.GHCR_TOKEN }} | docker login ghcr.io -u ${{ github.actor }} --password-stdin
          docker push ghcr.io/${{ github.repository }}:${{ github.sha }}
      # 部署 step：ssh 到服务器 / 调 K8s / 调云厂商 API，用 secrets 注入凭证
```

---

## 三、GitLab CI 对照（同思路不同语法）

`.gitlab-ci.yml`：
```yaml
stages: [build, test, deploy]
build:
  stage: build
  script: mvn -B package -DskipTests
test:
  stage: test
  script: mvn -B test
deploy:
  stage: deploy
  only: [main]                       # 只在上 main 时部署
  script:
    - docker build -t myapp:$CI_COMMIT_SHA .
    - ./deploy.sh
```

---

## 四、流水线设计要点

1. **分层跑、快慢分治**：lint/单测 最前最快（每次 push）；集成/E2E/镜像构建 靠后；部署 仅 main/发版触发。
2. **缓存依赖**：Maven `~/.m2`、npm `node_modules`、pip 用 action/cache，否则每次重新下载慢到哭。
3. **密钥绝不进代码**：用 CI 的 Secrets（如 `${{ secrets.DB_PASSWORD }}`），且**禁止 `echo $SECRET` 到日志**——会被记下来。
4. **产物（artifact）传递**：build 出的 jar/镜像，后续 stage 复用，别重复构建。
5. **测试失败即阻断**：门禁要硬，红了不准合入 / 不准部署。否则 CI 形同虚设。

---

## 五、反模式

- **把密码写进 `.yml`**：立刻进 git 历史，全网可见。→ Secrets 注入。
- **CI 里测试不全绿也放行**："先合再说"积累成技术债。
- **手动步骤卡在流水线中间**："构建完人工点一下再部署" → 要么全自动要么明确卡点（如生产需人工 approve）。
- **流水线 40 分钟**：没人愿意等，最终绕过。→ 分层 + 缓存压到 5~10 分钟内。

---

## 六、工程深度：CD 的"可回滚"比"能部署"更重要

一条只会往前部署、不会回滚的流水线，等于给你一把没刹车的车。生产 CD 必须在 pipeline 里内置回滚：保留上一个健康镜像标签 / 上一个部署版本号，出错一条命令退回。**结合 `05-docker.md` 的不可变镜像标签**，回滚就是"把 image 字段指回旧 digest"——秒级、确定、可审计。这也是为什么前面反复强调"别用 latest、要打版本标签"。
