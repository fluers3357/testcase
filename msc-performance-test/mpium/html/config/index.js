module.exports = {
    development: {
        host: '127.0.0.1',
        port: 9527,
        errorOverlay: true,
        devtool: 'cheap-module-eval-source-map',
        sourceMap: true,
        baseUrl: 'https://s3plus.sankuai.com/v1/mss_de6928b9387d43f0b5da79507447e8f2/weapp-audits-data/weapp-1632899326395/'
    },
    production: {
        sourceMap: true,
        devtool: '#source-map',
        baseUrl: './'
    }
}