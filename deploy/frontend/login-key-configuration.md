# Vue 生产登录公钥配置

生产环境通过 GitHub Actions 仓库变量
VUE_LOGIN_PUBLIC_KEY 注入 Java 对应的 RSA 公钥。

公钥更新后，必须通过新的受审提交重新构建并部署 Vue 镜像。
禁止将 Java RSA 私钥提交到前端或代码仓库。
