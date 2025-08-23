## 总结

View（有相应Shadow节点的View） 总数: 12

有效信息率（非ViewGroup节点总数 / 所有节点总数）：50.00%

View在屏内定义：View定位满足「 -0.1倍屏高 < y < 1.1倍屏高 且 -0.1倍屏宽 < x < 1.1倍屏宽 」以内的节点

屏内 View 总数: 12

屏外节点比例（屏外节点总数 / 所有节点总数）：0.00%

一定可以删掉的节点数： 2 个，占比 16.67%

可能可以删掉的节点数： 3 个，占比 25.00%


## 一定可删的冗余节点（后面的规则不会命中已被前面规则命中的节点）

View列表 - 不可见节点（不可见节点（INVISIBLE、GONE、0宽、0高），建议使用wx:if隐藏） 2 个：

```xml
<unknown reactId="273" id="" class="" style="" textContent="" />
<unknown reactId="275" id="" class="" style="" textContent="" />
```

View列表 - 空文本（文本内容为空，建议用wx:if隐藏） 0 个：

View列表 - 无样式自定义组件外壳节点（自定义组件外壳节点没有样式，建议使用虚拟节点优化） 0 个：

View列表 - View嵌套无样式文本（当前节点是View节点，且只有一个孩子节点，且该节点是文本节点，且文本节点没有样式信息） 0 个：

View列表 - 空自定义组件（自定义组件外壳节点没有子节点） 0 个：

View列表 - 屏外节点（屏外节点） 0 个：


## 可能可删的冗余节点（后面的规则不会命中已被前面规则命中的节点）

View列表 - 被遮挡节点（被其他View遮挡的View（按照View顺序，未考虑z-index顺序） 0 个：

View列表 - 无子节点（非文本、图片节点的容器节点没有子节点） 0 个：

View列表 - View嵌套文本（当前节点是View节点，且只有一个孩子节点，且该节点是文本节点） 0 个：

View列表 - 两代单传（当前节点只有一个孩子节点，其父节点也只有一个孩子节点） 1 个：

```xml
<mt-view reactId="5" id="" class="cbe82-hot-spot-container" style="" textContent="" />
```

View列表 - 仅有一个子节点（当前节点只有一个孩子节点） 2 个：

```xml
<com.meituan.msc.render.rn.n reactId="1" id="" class="" style="display:flex;flex-direction:column" textContent="" />
<mt-view reactId="7" id="" class="cbe82-navi-container" style="margin-top:73rpx;background:#00000000" textContent="" />
```


## 节点计数：

- mt-view: 5
- mt-image: 2
- mt-text: 2
- unknown: 2
- com.meituan.msc.render.rn.n: 1



## 节点列表：

```xml
<com.meituan.msc.render.rn.n reactId="1" id="" class="" style="display:flex;flex-direction:column" textContent="" redundantTag="仅有一个子节点">
    <mt-view reactId="269" id="pageContainer" class="p-page-container" style="background-color:#F5F5F6;" textContent="">
        <mt-view reactId="7" id="" class="cbe82-navi-container" style="margin-top:73rpx;background:#00000000" textContent="" redundantTag="仅有一个子节点">
            <mt-view reactId="5" id="" class="cbe82-hot-spot-container" style="" textContent="" redundantTag="两代单传,仅有一个子节点">
                <mt-image reactId="3" id="" class="cbe82-back-img" style="" textContent="https://p0.meituan.net/travelcube/ac82e8136a6e5f4c21d113a982b95b33615.png" />
            </mt-view>
        </mt-view>
        <mt-view reactId="267" id="" class="p-loading-view" style="" textContent="">
            <unknown reactId="273" id="" class="" style="" textContent="" redundantTag="不可见节点,无子节点" />
            <unknown reactId="275" id="" class="" style="" textContent="" redundantTag="不可见节点,无子节点" />
            <mt-view reactId="265" id="" class="p-empty-view" style="" textContent="">
                <mt-image reactId="277" id="" class="p-empty-image" style="" textContent="https://p0.meituan.net/travelcube/e7c5ec4bf73211a3fd8afff195732dba12505.png" />
                <mt-text reactId="283" id="" class="p-error-message" style="" textContent="啊哦，网络悄悄跑到外星球去了～" />
                <mt-text reactId="287" id="" class="p-retry-button" style="" textContent="重新加载" />
            </mt-view>
        </mt-view>
    </mt-view>
</com.meituan.msc.render.rn.n>
```