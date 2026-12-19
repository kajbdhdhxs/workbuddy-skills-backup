# 现网核查流程与红线

**推荐给用户之前，每个候选库至少核活一次。** 本技能不存本地知识库，所有候选都来自实时检索；
但**检索结果同样会过期**——搜到的文章可能是一年前的，引用的库可能已经死了。
搜索解决"有没有"，核活解决"现在还活着吗"。

## 一、核查什么

| 项 | 为什么 | 来源 |
|----|--------|------|
| 最新版本 + 发布时间 | 判断是否还在维护 | npm registry / Maven Central / GitHub releases |
| 仓库是否 Archived / Deprecated | 直接否决 | GitHub API |
| 最近提交时间 | 比发版更灵敏的活跃度信号 | GitHub `pushed_at` |
| 周下载量 / 使用面 | 太小众意味着踩坑无人可问 | npm downloads API |
| License | 商业项目红线 | registry `license` 字段 |
| 包体积 / 依赖数 | 引入成本 | bundlephobia / registry `dependencies` |
| 框架绑定 | 与用户技术栈是否兼容 | README / peerDependencies |
| 是否被替代 | 官方文档里常写"被 X 取代" | README、deprecated 字段 |

## 二、脚本用法

```bash
# npm / PyPI 包（多个一起查）
python scripts/check_pkg.py sortablejs @dnd-kit/react

# Maven 坐标
python scripts/check_pkg.py --maven com.baomidou:mybatis-plus-core
python scripts/check_pkg.py --maven org.springframework.cloud:spring-cloud-gateway

# 只看结论行（过/警惕/否决）
python scripts/check_pkg.py moment --brief
```

脚本输出：版本 / 发布时间 / 距今月数 / 周下载 / License / 直接与传递依赖数 / 是否归档 / 风险标记。

脚本依赖网络，失败时降级用手工命令或直接告知用户"未能核实"。

## 三、红线判定

| 判定 | 条件 | 处置 |
|------|------|------|
| 🚫 否决 | 仓库已 Archived，或包被标记 deprecated，或最后发版 > 24 个月 | 不推荐。若用户已在用，提示迁移 |
| ⚠️ 警惕 | 最后发版 12–24 个月，或周下载 < 1k，或 open issues 长期堆积 | 可以推荐，但必须标注风险 |
| ⚠️ 提醒 | License 为 GPL/AGPL/SSPL 且项目商业闭源 | 必须显式提醒，不能默默放进候选 |
| ⚠️ 提醒 | 框架强绑定与用户栈不符（如仅支持 Vue 2 / React 17） | 直接剔除或标注需改造 |
| ✅ 通过 | 12 个月内有发版 + 下载量健康 + License 安全 + 栈匹配 | 正常推荐 |

## 四、手工兜底命令

```bash
# 版本与 License
npm view <pkg> version time.modified license dependencies peerDependencies

# 下载量
curl -s https://api.npmjs.org/downloads/point/last-week/<pkg>

# 是否已废弃
npm view <pkg> deprecated

# Maven 最新版（直查 metadata，比 solrsearch 稳；国内可用阿里云镜像）
curl -s https://maven.aliyun.com/repository/public/com/baomidou/mybatis-plus-core/maven-metadata.xml
```

## 五、核查结果的呈现方式

不要把原始数据甩给用户。转成一句人话：

- ❌ "moment 已于 2020 年进入维护模式，官方不再新增特性，新项目建议 dayjs。"
- ✅ "sortablejs 上个月还有发版，周下载 90 万，MIT 协议，Vue 生态有现成封装 vuedraggable——这个场景我建议用它。"

未核实的库不要写进推荐列表。宁可少推荐一个，也不要推荐一个已死的库。
