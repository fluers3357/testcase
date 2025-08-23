const webpack = require('webpack')
const merge = require('webpack-merge')
const baseConfig = require('./webpack.base.conf')
const HtmlWebpackPlugin = require('html-webpack-plugin')
const FriendlyErrorsPlugin = require('friendly-errors-webpack-plugin')
const config = require('../config')
const {
    styleLoaders
} = require('../config/loaders')

const MODE = 'development'

module.exports = merge(baseConfig, {
    module: {
        rules: styleLoaders({
            sourceMap: config[MODE].sourceMap,
            usePostCSS: true
        })
    },
    devtool: config[MODE].devtool,
    devServer: {
        hot: true,
        compress: true,
        host: config[MODE].host,
        port: config[MODE].port,
        overlay: config[MODE].errorOverlay ? {
            warnings: false,
            errors: true
        } : false,
        quiet: true,
        watchOptions: {
            poll: false
        }
    },
    plugins: [
        new webpack.DefinePlugin({
            'process.env.BASE_URL': `"${config[MODE].baseUrl}"`
        }),
        new webpack.HotModuleReplacementPlugin(),
        new HtmlWebpackPlugin({
            template: 'index.html'
        }),
        new FriendlyErrorsPlugin({
            compilationSuccessInfo: {
                messages: [`Server running at: http://${config[MODE].host}:${config[MODE].port}`],
            }
        })
    ]
})