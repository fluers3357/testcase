export default [

    {
        script: './reports/event-batch.js',
        name: '事件打点_均值',
        type: 'group',
        outdir: 'event' 
    },
    {
        script: './reports/task-batch.js',
        name: '任务耗时_均值',
        type: 'group',
        outdir: 'task'
    },
    {
        script: './reports/task-batch-sum.js',
        name: '任务耗时_均值_聚合',
        type: 'group',
        outdir: 'task'
    },
    {
        script: './reports/list-summary.js',
        name: '长列表性能',
        type: 'single',
        outdir: 'list'
    },
    {
        script: './reports/list-summary-batch.js',
        name: '长列表性能_整组平均',
        type: 'single',
        outdir: 'list'
    },
    {
        script: './reports/render-summary.js',
        name: '渲染性能',
        type: 'single',
        outdir: 'render'
    },
    {
        script: './reports/render-summary-batch.js',
        name: '渲染性能_整组平均',
        type: 'single',
        outdir: 'render'
    }
    // {
    //     script: './reports/event-timestamp-group-compare.js',
    //     name: '事件打点_两组比较',
    //     type: 'group_compare',
    //     outdir: 'event'                 
    // },
    // {
    //     script: './reports/task-duration-group.js',
    //     name: '任务耗时_均值',
    //     type: 'group',
    //     outdir: 'task'           
    // },
    // {
    //     script: './reports/task-duration-group-compare.js',
    //     name: '任务耗时_两组比较',
    //     type: 'group_compare',
    //     outdir: 'task'            
    // },
    // {
    //     script: './reports/render.js',
    //     name: '渲染',
    //     type: 'round',
    //     outdir: 'render'  
                     
    // },
    // {
    //     script: './reports/render-group.js',
    //     name: '渲染_均值',
    //     type: 'group',
    //     outdir: 'render'  
    // },
    // {
    //     script: './reports/render-group-compare.js',
    //     name: '渲染_两组比较',
    //     type: 'group_compare',
    //     outdir: 'render'                  
    // },
    // {
    //     script: './reports/custom-query.js',
    //     name: 'FP2FSP',
    //     type: 'round',
    //     outdir: 'fp2fsp'             
    // },
    // {
    //     script: './reports/custom-query.js',
    //     name: 'FP2FSP_均值',
    //     type: 'group',
    //     outdir: 'fp2fsp'            
    // },
    // {
    //     script: './reports/custom-query-group-compare.js',
    //     name: 'FP2FSP_两组比较',
    //     type: 'group_compare',
    //     outdir: 'fp2fsp'                     
    // }
]





