# 可选 Docker 部署文件规范

Docker 部署为可选项：初始化/补全时必须先询问用户是否需要容器化部署，只有用户确认后才创建以下文件；未确认时不创建 `docker/`、`.dockerignore`，也不添加容器相关 justfile 任务。检查模式仅在存在 Docker 文件时核对规范。

**直接按模板生成**：由 AI 读取 `assets/ci/docker/` 中的模板，组装 Dockerfile、替换占位符、按项目裁剪后写入目标项目（不使用交互脚本）。

## 文件清单与模板

| 产物 | 必要性 | 模板（`assets/ci/docker/`） | 说明 |
| --- | --- | --- | --- |
| `docker/Dockerfile` | Docker 启用时必备 | `rust.1.Dockerfile` / `python.1.Dockerfile` + 运行时层 | 编译层与运行时层按顺序拼接成完整多阶段 Dockerfile |
| `docker/CN.Dockerfile` | Docker 启用时必备 | `rust.1.CN.Dockerfile` / `python.1.CN.Dockerfile` + 运行时层 | 中国境内构建专用；镜像源配置只在编译层 |
| `docker/compose.yaml` | Docker 启用时必备 | `compose.yaml` | 用 `__APP_*` 占位符，按项目替换；默认拉取镜像，保留 build 段可本地构建 |
| `docker/docker-bake.hcl` | Docker 启用时必备 | `docker-bake.hcl` | docker-dev/release 工作流使用的 bake 定义 |
| `.github/workflows/docker-dev.yml` | Docker 启用时必备 | `docker-dev.yml` | 复制到工作流目录 |
| `.github/workflows/docker-release.yml` | Docker 启用时必备 | `docker-release.yml` | 复制到工作流目录 |
| `README.md`（新增/追加部署段） | 可选 | `readme-deploy.md` | 复制到项目根并内嵌 compose 内容（移除 build 段或按需保留） |
| 根 `.dockerignore` | Docker 启用时必备 | `dockerignore`（复制为 `.dockerignore`） | 排除构建产物、依赖、密钥与编辑器文件 |

运行时层：语言专属 `<lang>.2.Dockerfile`（如 `python.2.Dockerfile`）存在时优先使用，否则使用通用 `cc-debian13.Dockerfile`（distroless，Rust 二进制）。

组装方式：`docker/Dockerfile` = 编译层文件全文 + 空行 + 运行时层文件全文；`docker/CN.Dockerfile` = CN 编译层全文 + 空行 + 同一运行时层全文。模板中的 `myapp` 替换为项目名/二进制名；`compose.yaml` 中 `__APP_NAME__`、`__APP_IMAGE__`、`__APP_CONTAINER__`、`__APP_HOST__` 替换为项目名与 `ghcr.io/ORG/REPO`；`docker-release.yml`、`README.md` 中的 `ORG`/`REPO` 替换为组织/项目名。

## Dockerfile 约定

- `docker/Dockerfile` 使用官方源（`rust:1-trixie` / `python:3.13-slim` 等）；`docker/CN.Dockerfile` 仅替换镜像源配置，其余阶段与配置必须一致：
  - apt：`deb.debian.org` → `mirrors.aliyun.com`；
  - Rust：cargo 配置 `${source.crates-io}` 指向 rsproxy sparse index，`RUSTUP_DIST_SERVER=https://rsproxy.cn`；
  - Python：`UV_DEFAULT_INDEX=https://pypi.tuna.tsinghua.edu.cn/simple`（或 pip 同源镜像）。
- 构建命令写入文件注释：`docker build -f docker/CN.Dockerfile -t <project>:dev .`（中国网络）与 `docker build -f docker/Dockerfile -t <project>:dev .`（国际/上线）。
- 编译层只负责构建，运行时层只保留运行所需产物；镜像源配置只写入编译层，最终运行镜像不含镜像源或代理配置。
- 运行阶段暴露真实监听端口并声明持久化卷；避免写入密钥或私有凭据。若运行镜像支持非 root 用户，优先切换非 root（如 distroless `:nonroot` 或 `useradd` + `USER`）。
- 若项目含前端且编译期嵌入二进制（rust-embed 等），编译层需先构建前端并确保产物在 cargo 编译前就位；`.dockerignore` 排除本地过期产物。
- 新增语言 Dockerfile 模板放在 `assets/ci/docker/<lang>.1.Dockerfile` 与 `<lang>.1.CN.Dockerfile`（可选 `<lang>.2.Dockerfile` 运行时层）。

## docker/compose.yaml 约定

参考 `assets/ci/docker/compose.yaml`：

- 从仓库根执行 `docker compose -f docker/compose.yaml up -d`；`build.context: ..` 指向仓库根，`dockerfile: docker/Dockerfile`。
- 默认使用 `image: ghcr.io/ORG/REPO:latest` 拉取预构建镜像；`--build` 时用本地 `docker/Dockerfile` 构建。
- `env_file` 指向同目录 `.env`（`required: false`）；端口、服务名、容器名、主机名用真实项目值替换。
- 复制 `readme-deploy.md` 片段时将 compose 内容（移除 `build:` 段）内嵌到项目 `README.md`。
- 若 compose 挂载仓库根 `data/`，确保 `.gitignore` 忽略 `/data`；存在 `docker/.env` 时一并忽略。

## 检查核对清单

1. 是否已询问用户并仅在确认后创建 `docker/` 与 `.dockerignore`。
2. `docker/Dockerfile` 与 `docker/CN.Dockerfile` 是否同时存在，且仅镜像源配置不同；文件顶部是否注明两种构建命令。
3. 占位符 `myapp`、`__APP_NAME__`、`__APP_IMAGE__`、`ORG`/`REPO` 等是否已替换为项目真实信息。
4. 是否为多阶段构建、运行阶段镜像是否合理，是否声明真实 `EXPOSE` 与必要 `VOLUME`。
5. `docker/compose.yaml` 的 `build.context` / `dockerfile` 是否指向仓库根与 `docker/Dockerfile`，端口/环境变量是否与项目一致。
6. 根 `.dockerignore` 是否排除构建产物、本地数据、`.env`、`.git`、`.venv` 等。
7. 若挂载 `data/` 目录，`.gitignore` 是否已忽略；未确认 Docker 时是否保持无新增容器文件。
