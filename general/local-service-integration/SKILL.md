---
name: local-service-integration
description: "用户问第三方项目能否不用Docker本地跑并被Hermes调用时，给安装与冒烟步骤。"
author: Hermes Agent
license: MIT
version: 1.0.0
metadata:
  hermes:
    tags: [integration, local-service, docker-free, http-api, evaluation]
---

# 第三方本地服务：能否不用 Docker 运行并被 Hermes 调用

## When to Use

- 用户给一个 GitHub/开源项目，问能不能不用 Docker 本地跑、能不能被 Hermes 调用或工具化。
- 想起一个本地 HTTP 服务或 CLI，让 agent 通过 API/终端去调用。
- 需要判断它到底能不能产出数据，而不只是"启动成功"。

结论先行，分三种：能直接跑 / 缺用户提供的东西才能跑 / 不能跑（给证据）。不要只说"能装"。

## 流程

1. **找非 Docker 路径**。读 README 的部署节和 `docs/` 里的部署文档，优先看 `start.sh`、`Makefile`、手动 venv 步骤。Docker 常是"推荐"而非唯一方式；同时分清运行依赖和开发依赖（`requirements-runtime.txt` vs `requirements.txt`），别把测试依赖装进运行环境。
2. **确定调用面**。grep 路由定义（FastAPI 的 `@router.` / `app.get`，Express 的 `app.get`），或访问 `/docs`、`/openapi.json`。判断它是 HTTP 服务、CLI，还是 MCP 服务器——决定 Hermes 用 curl/工具，还是直接跑命令。纯 CLI 的不用起服务，terminal 直接调即可。
3. **查认证面**。看有没有鉴权中间件或依赖（`Depends(auth)`、`middleware`）。没有就按"无鉴权"处理：必须绑 `127.0.0.1`，不要 `0.0.0.0`。默认账号密码（admin/admin123 类）只保护 UI，不等于 API 有保护。
4. **列出必须由用户提供的东西**：登录态/cookie 文件、API key、账号、浏览器。先列清单，再决定能测到哪一步；不要自己编凭据。
5. **安装**。项目专用 venv（别撑系统 Python），装运行依赖；国内源走清华镜像。Python 优先 3.12/3.13，3.14+ 常没有预编译 wheel。只要 API 就跳前端构建——后端路由不依赖 `dist`，根路径会提示缺构建产物，但 `/api` 正常。
6. **启动**：绑 `127.0.0.1:<port>`，后台运行，日志写文件。先打 `/health`，拿到健康响应再说服务正常。
7. **按序冒烟**：健康 → 建一个最小资源 → 列表/读取 → 读回刚建的那条。每步记录状态码和返回体；"启动成功"不等于接口能用。
8. **边界陈述**：读路径需要外部账号/数据时，只能验证通路，明确说"还没测到数据"；把缺的东西交给用户（如登录态 JSON），用户提供后补测。不要用假数据充数。

## 坑

- 读端点常用派生文件名（如 `<keyword>_full_data.jsonl`），按名字直猜 404 很正常：先查列表端点，或看代码里文件名怎么拼。
- 空表插入第一条可能得到 id=0（`MAX(id)+1` 在空表里是 -1+1）。不致命，但别误当成创建失败。
- 浏览器类项目会自启 Chromium/系统 Chrome。用户的默认规则是不用无头浏览器、不新建 Chrome 实例（1688 找品是既定例外）；装或跑前先看它会不会拉浏览器，会就先提醒，别默认开。
- 前端没构建时根路径 500、`/api` 正常，别误判服务挂了。
- 404 分两类：连接拒绝是服务没起来，JSON 404 是路由在但资源/文件名不对。看响应体，不要只看状态码猜。
- 自带默认管理账号且 API 无鉴权时，验证完或长期运行前改口令、确认只在本地监听。

## 给用户的输出

一句结论 + 安装/启动命令 + 已验证到哪一步 + 还缺什么（用户必须提供的东西）。不要贴思考过程。