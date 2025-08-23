const webpack = require('webpack')
const merge = require('webpack-merge')
const HtmlWebpackPlugin = require('html-webpack-plugin')
const ExtractTextPlugin = require('extract-text-webpack-plugin')
const OptimizeCSSPlugin = require('optimize-css-assets-webpack-plugin')
const UglifyJsPlugin = require('uglifyjs-webpack-plugin')
const {
    CleanWebpackPlugin
} = require('clean-webpack-plugin')
const config = require('../config')
const path = require('path')
const {
    styleLoaders
} = require('../config/loaders')
const baseConfig = require('./webpack.base.conf')

const MODE = 'production'

module.exports = merge(baseConfig, {
    module: {
        rules: styleLoaders({
            sourceMap: config[MODE].sourceMap,
            extract: true,
            usePostCSS: true
        })
    },
    devtool: config[MODE].sourceMap ? config[MODE].devtool : false,
    output: {
        path: path.resolve(__dirname, '../dist'),
        filename: 'js/[name].[hash:8].js',
        chunkFilename: 'js/[id].[hash:8].js'
    },
    plugins: [
        new webpack.DefinePlugin({
            'process.env.BASE_URL': `"${config[MODE].baseUrl}"`
        }),
        new CleanWebpackPlugin(),
        new UglifyJsPlugin({
            uglifyOptions: {
                compress: {
                    warnings: false
                }
            },
            sourceMap: config[MODE].sourceMap,
            parallel: true
        }),
        new ExtractTextPlugin({
            filename: 'css/[name].[contenthash:8].css',
            allChunks: true,
        }),
        new OptimizeCSSPlugin({
            cssProcessorOptions: config[MODE].sourceMap ?
                {
                    safe: true,
                    map: {
                        inline: false
                    }
                } :
                {
                    safe: true
                }
        }),
        new HtmlWebpackPlugin({
            template: 'index.html',
            inject: true,
            minify: {
                removeComments: true,
                collapseWhitespace: true,
                removeAttributeQuotes: true
            },
            chunksSortMode: 'dependency',
            favicon: './favicon.ico'
        })
    ]
})