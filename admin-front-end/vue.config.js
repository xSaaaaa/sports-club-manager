const { defineConfig } = require('@vue/cli-service')
module.exports = defineConfig({
  publicPath: process.env.VUE_APP_ADMIN_BASE || '/',
  transpileDependencies: true,
  devServer: {
    host: "127.0.0.1",
    https: false,
    port: 8082,
    proxy: {
      "/admin/api": {
        target: "http://127.0.0.1:8081/",
        // target: "https://admin.your-club.com/",
        ws: true,
        changeOrigin: false
      }
    }
  }
})

