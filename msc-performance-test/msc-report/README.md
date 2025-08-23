# 使用

## 查看本地目录中的report.html

使用浏览器直接打开report.html的话，加载数据会失败，原因是file域无法跨域。之前还能通过给浏览器添加`-–allow-file-access-from-files`启动参数来实现，但是最新版的Chrome无法这么做了。

可以使用下面的方式：

1. 在 VS Code 上安装一个 `Live Server` 插件；
2. 用 VS Code 打开 result 目录；
3. 在 report.html 文件处，右击“Open With Live Server”，之后弹出的浏览器会正常展示测试报告页面。

# 开发与维护

执行 `yarn start` 进行开发调试。

执行 `yarn build` 打包。

## 开发规范

使用 React Hooks 开发组件

| 目录      | 作用                 |
| --------- | -------------------- |
| pages     | 存放页面             |
| component | 公共组件             |
| section   | 存放主页的某一个模块 |
| api       | 存放获取数据的代码   |

## 开发环境配置

安装node、yarn：

```sh
brew install node yarn
```

换为公司的源：

```sh
npm set registry http://r.npm.sankuai.com/
```

## 开发流程

1. 在线上找一个job，将其`result`目录下载下来，解压到`msc-performance-test`目录下，用作页面的测试数据；
2. 执行 `yarn start` 然后会自动打开浏览器，并跳转到 [http://localhost:3000](http://localhost:3000) 预览；
3. 修改 `src` 目录下的代码进行开发，浏览器中的页面会热更新，不需要手动刷新；
4. 开发完毕后，执行`yarn build`之后，会在当前 `build` 目录中生成新的报告HTML相关文件；
5. 将代码push到远端，在Jenkins中执行测试，打开结果中的index.html看结果就行了。

## 用到的技术

- [React](https://zh-hans.reactjs.org/)

- [React Hooks](https://zh-hans.reactjs.org/docs/hooks-intro.html)

- [使用React Hooks模拟生命周期](https://juejin.cn/post/6844903921442373639)

- [公司的MTD组件库](https://mtdui.sankuai.com/mtd/react/getting-started)

- [unstated-next](https://github.com/jamiebuilds/unstated-next/blob/master/README-zh-cn.md) React数据流方案

- [Sass](https://www.sass.hk/guide/) 给普通的CSS增加变量功能

