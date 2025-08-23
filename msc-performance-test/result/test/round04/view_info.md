## 总结

View（有相应Shadow节点的View） 总数: 109

有效信息率（非ViewGroup节点总数 / 所有节点总数）：61.47%

View在屏内定义：View定位满足「 -0.1倍屏高 < y < 1.1倍屏高 且 -0.1倍屏宽 < x < 1.1倍屏宽 」以内的节点

屏内 View 总数: 84

屏外节点比例（屏外节点总数 / 所有节点总数）：22.94%

一定可以删掉的节点数： 58 个，占比 53.21%

可能可以删掉的节点数： 31 个，占比 28.44%


## 一定可删的冗余节点（后面的规则不会命中已被前面规则命中的节点）

View列表 - 不可见节点（不可见节点（INVISIBLE、GONE、0宽、0高），建议使用wx:if隐藏） 24 个：

```xml
<mt-view reactId="63" id="" class="c5a8b-btn" style="" textContent="" />
<mt-view reactId="93" id="" class="c5a8b-btn" style="" textContent="" />
<mt-view reactId="123" id="" class="c5a8b-btn" style="" textContent="" />
<mt-view reactId="187" id="" class="c5a8b-btn" style="" textContent="" />
<mt-view reactId="217" id="" class="c5a8b-btn" style="" textContent="" />
<mt-view reactId="247" id="" class="c5a8b-btn" style="" textContent="" />
<mt-view reactId="23" id="" class="c23e6-line-3" style="" textContent="" />
<mt-view reactId="25" id="" class="c23e6-line-4" style="" textContent="" />
<mt-view reactId="27" id="" class="c23e6-line-5" style="" textContent="" />
<mt-view reactId="43" id="" class="c5a8b-line-1" style="" textContent="" />
<mt-view reactId="73" id="" class="c5a8b-line-1" style="" textContent="" />
<mt-view reactId="103" id="" class="c5a8b-line-1" style="" textContent="" />
<mt-view reactId="147" id="" class="c23e6-line-3" style="" textContent="" />
<mt-view reactId="149" id="" class="c23e6-line-4" style="" textContent="" />
<mt-view reactId="153" id="" class="c23e6-line-5" style="" textContent="" />
<mt-view reactId="167" id="" class="c5a8b-line-1" style="" textContent="" />
<mt-view reactId="197" id="" class="c5a8b-line-1" style="" textContent="" />
<mt-view reactId="227" id="" class="c5a8b-line-1" style="" textContent="" />
<mt-view reactId="47" id="" class="c5a8b-line-2-row-2" style="" textContent="" />
<mt-view reactId="77" id="" class="c5a8b-line-2-row-2" style="" textContent="" />
<mt-view reactId="107" id="" class="c5a8b-line-2-row-2" style="" textContent="" />
<mt-view reactId="173" id="" class="c5a8b-line-2-row-2" style="" textContent="" />
<mt-view reactId="203" id="" class="c5a8b-line-2-row-2" style="" textContent="" />
<mt-view reactId="233" id="" class="c5a8b-line-2-row-2" style="" textContent="" />
```

View列表 - 空文本（文本内容为空，建议用wx:if隐藏） 0 个：

View列表 - 无样式自定义组件外壳节点（自定义组件外壳节点没有样式，建议使用虚拟节点优化） 9 个：

```xml
</packages/explosive-product/components/bone-page/index reactId="263" id="" class="" style="" textContent="" />
</packages/explosive-product/components/bone-page/components/merchant-card/index reactId="35" id="" class="" style="" textContent="" />
</packages/explosive-product/components/bone-page/components/coupon-card/index reactId="67" id="" class="" style="" textContent="" />
</packages/explosive-product/components/bone-page/components/coupon-card/index reactId="97" id="" class="" style="" textContent="" />
</packages/explosive-product/components/bone-page/components/coupon-card/index reactId="127" id="" class="" style="" textContent="" />
</packages/explosive-product/components/bone-page/components/merchant-card/index reactId="159" id="" class="" style="" textContent="" />
</packages/explosive-product/components/bone-page/components/coupon-card/index reactId="193" id="" class="" style="" textContent="" />
</packages/explosive-product/components/bone-page/components/coupon-card/index reactId="223" id="" class="" style="" textContent="" />
</packages/explosive-product/components/bone-page/components/coupon-card/index reactId="253" id="" class="" style="" textContent="" />
```

View列表 - View嵌套无样式文本（当前节点是View节点，且只有一个孩子节点，且该节点是文本节点，且文本节点没有样式信息） 0 个：

View列表 - 空自定义组件（自定义组件外壳节点没有子节点） 0 个：

View列表 - 屏外节点（屏外节点） 25 个：

```xml
<mt-view reactId="255" id="" class="c9276-btn" style="" textContent="" />
<mt-view reactId="189" id="" class="c5a8b-coupon-content" style="" textContent="" />
<mt-view reactId="219" id="" class="c5a8b-coupon-content" style="" textContent="" />
<mt-view reactId="249" id="" class="c5a8b-coupon-content" style="" textContent="" />
<mt-view reactId="165" id="" class="c5a8b-coupon-image-warp" style="" textContent="" />
<mt-view reactId="185" id="" class="c5a8b-coupon-info" style="" textContent="" />
<mt-view reactId="195" id="" class="c5a8b-coupon-image-warp" style="" textContent="" />
<mt-view reactId="215" id="" class="c5a8b-coupon-info" style="" textContent="" />
<mt-view reactId="225" id="" class="c5a8b-coupon-image-warp" style="" textContent="" />
<mt-view reactId="245" id="" class="c5a8b-coupon-info" style="" textContent="" />
<mt-view reactId="175" id="" class="c5a8b-line-2" style="" textContent="" />
<mt-view reactId="177" id="" class="c5a8b-line-3" style="" textContent="" />
<mt-view reactId="179" id="" class="c5a8b-line-4" style="" textContent="" />
<mt-view reactId="183" id="" class="c5a8b-line-5" style="" textContent="" />
<mt-view reactId="205" id="" class="c5a8b-line-2" style="" textContent="" />
<mt-view reactId="207" id="" class="c5a8b-line-3" style="" textContent="" />
<mt-view reactId="209" id="" class="c5a8b-line-4" style="" textContent="" />
<mt-view reactId="213" id="" class="c5a8b-line-5" style="" textContent="" />
<mt-view reactId="235" id="" class="c5a8b-line-2" style="" textContent="" />
<mt-view reactId="237" id="" class="c5a8b-line-3" style="" textContent="" />
<mt-view reactId="239" id="" class="c5a8b-line-4" style="" textContent="" />
<mt-view reactId="243" id="" class="c5a8b-line-5" style="" textContent="" />
<mt-view reactId="169" id="" class="c5a8b-line-2-row-1" style="" textContent="" />
<mt-view reactId="199" id="" class="c5a8b-line-2-row-1" style="" textContent="" />
<mt-view reactId="229" id="" class="c5a8b-line-2-row-1" style="" textContent="" />
```


## 可能可删的冗余节点（后面的规则不会命中已被前面规则命中的节点）

View列表 - 被遮挡节点（被其他View遮挡的View（按照View顺序，未考虑z-index顺序） 0 个：

View列表 - 无子节点（非文本、图片节点的容器节点没有子节点） 26 个：

```xml
<mt-view reactId="37" id="" class="c9276-line-1" style="" textContent="" />
<mt-view reactId="129" id="" class="c9276-btn" style="" textContent="" />
<mt-view reactId="163" id="" class="c9276-line-1" style="" textContent="" />
<mt-view reactId="9" id="" class="c23e6-poi-image-warp" style="" textContent="" />
<mt-view reactId="39" id="" class="c5a8b-coupon-image-warp" style="" textContent="" />
<mt-view reactId="69" id="" class="c5a8b-coupon-image-warp" style="" textContent="" />
<mt-view reactId="99" id="" class="c5a8b-coupon-image-warp" style="" textContent="" />
<mt-view reactId="135" id="" class="c23e6-poi-image-warp" style="" textContent="" />
<mt-view reactId="13" id="" class="c23e6-line-1" style="" textContent="" />
<mt-view reactId="53" id="" class="c5a8b-line-3" style="" textContent="" />
<mt-view reactId="55" id="" class="c5a8b-line-4" style="" textContent="" />
<mt-view reactId="57" id="" class="c5a8b-line-5" style="" textContent="" />
<mt-view reactId="83" id="" class="c5a8b-line-3" style="" textContent="" />
<mt-view reactId="85" id="" class="c5a8b-line-4" style="" textContent="" />
<mt-view reactId="87" id="" class="c5a8b-line-5" style="" textContent="" />
<mt-view reactId="113" id="" class="c5a8b-line-3" style="" textContent="" />
<mt-view reactId="115" id="" class="c5a8b-line-4" style="" textContent="" />
<mt-view reactId="117" id="" class="c5a8b-line-5" style="" textContent="" />
<mt-view reactId="137" id="" class="c23e6-line-1" style="" textContent="" />
<mt-view reactId="15" id="" class="c23e6-line-2-row-1" style="" textContent="" />
<mt-view reactId="17" id="" class="c23e6-line-2-row-2" style="" textContent="" />
<mt-view reactId="45" id="" class="c5a8b-line-2-row-1" style="" textContent="" />
<mt-view reactId="75" id="" class="c5a8b-line-2-row-1" style="" textContent="" />
<mt-view reactId="105" id="" class="c5a8b-line-2-row-1" style="" textContent="" />
<mt-view reactId="139" id="" class="c23e6-line-2-row-1" style="" textContent="" />
<mt-view reactId="143" id="" class="c23e6-line-2-row-2" style="" textContent="" />
```

View列表 - View嵌套文本（当前节点是View节点，且只有一个孩子节点，且该节点是文本节点） 0 个：

View列表 - 两代单传（当前节点只有一个孩子节点，其父节点也只有一个孩子节点） 2 个：

```xml
<mt-view reactId="5" id="" class="cbe82-hot-spot-container" style="" textContent="" />
<mt-view reactId="265" id="" class="" style="" textContent="" />
```

View列表 - 仅有一个子节点（当前节点只有一个孩子节点） 3 个：

```xml
<com.meituan.msc.render.rn.n reactId="1" id="" class="" style="display:flex;flex-direction:column" textContent="" />
<mt-view reactId="7" id="" class="cbe82-navi-container" style="margin-top:73rpx;background:#00000000" textContent="" />
<mt-view reactId="267" id="" class="p-list-container" style="background-color: #D8D8D8" textContent="" />
```


## 节点计数：

- mt-view: 98
- /packages/explosive-product/components/bone-page/components/coupon-card/index: 6
- /packages/explosive-product/components/bone-page/components/merchant-card/index: 2
- com.meituan.msc.render.rn.n: 1
- mt-image: 1
- /packages/explosive-product/components/bone-page/index: 1



## 节点列表：

```xml
<com.meituan.msc.render.rn.n reactId="1" id="" class="" style="display:flex;flex-direction:column" textContent="" redundantTag="仅有一个子节点">
    <mt-view reactId="269" id="pageContainer" class="p-page-container" style="background-color:#D8D8D8;" textContent="">
        <mt-view reactId="7" id="" class="cbe82-navi-container" style="margin-top:73rpx;background:#00000000" textContent="" redundantTag="仅有一个子节点">
            <mt-view reactId="5" id="" class="cbe82-hot-spot-container" style="" textContent="" redundantTag="两代单传,仅有一个子节点">
                <mt-image reactId="3" id="" class="cbe82-back-img" style="" textContent="https://p1.meituan.net/travelcube/b5e07614c424951d8b941f95f217ec67414.png" />
            </mt-view>
        </mt-view>
        <mt-view reactId="267" id="" class="p-list-container" style="background-color: #D8D8D8" textContent="" redundantTag="仅有一个子节点">
            <mt-view reactId="265" id="" class="" style="" textContent="" redundantTag="两代单传,仅有一个子节点">
                </packages/explosive-product/components/bone-page/index reactId="263" id="" class="" style="" textContent="" redundantTag="无样式自定义组件外壳节点,两代单传,仅有一个子节点">
                    <mt-view reactId="259" id="" class="c9276-bone-page" style="" textContent="">
                        <mt-view reactId="133" id="" class="c9276-merchant" style="" textContent="">
                            </packages/explosive-product/components/bone-page/components/merchant-card/index reactId="35" id="" class="" style="" textContent="" redundantTag="无样式自定义组件外壳节点,仅有一个子节点">
                                <mt-view reactId="33" id="" class="c23e6-merchant-card" style="" textContent="">
                                    <mt-view reactId="9" id="" class="c23e6-poi-image-warp" style="" textContent="" redundantTag="无子节点" />
                                    <mt-view reactId="29" id="" class="c23e6-poi-info" style="" textContent="">
                                        <mt-view reactId="13" id="" class="c23e6-line-1" style="" textContent="" redundantTag="无子节点" />
                                        <mt-view reactId="19" id="" class="c23e6-line-2" style="" textContent="">
                                            <mt-view reactId="15" id="" class="c23e6-line-2-row-1" style="" textContent="" redundantTag="无子节点" />
                                            <mt-view reactId="17" id="" class="c23e6-line-2-row-2" style="" textContent="" redundantTag="无子节点" />
                                        </mt-view>
                                        <mt-view reactId="23" id="" class="c23e6-line-3" style="" textContent="" redundantTag="不可见节点,无子节点" />
                                        <mt-view reactId="25" id="" class="c23e6-line-4" style="" textContent="" redundantTag="不可见节点,无子节点" />
                                        <mt-view reactId="27" id="" class="c23e6-line-5" style="" textContent="" redundantTag="不可见节点,无子节点" />
                                    </mt-view>
                                </mt-view>
                            <//packages/explosive-product/components/bone-page/components/merchant-card/index>
                            <mt-view reactId="37" id="" class="c9276-line-1" style="" textContent="" redundantTag="无子节点" />
                            </packages/explosive-product/components/bone-page/components/coupon-card/index reactId="67" id="" class="" style="" textContent="" redundantTag="无样式自定义组件外壳节点,仅有一个子节点">
                                <mt-view reactId="65" id="" class="c5a8b-coupon-content" style="" textContent="">
                                    <mt-view reactId="39" id="" class="c5a8b-coupon-image-warp" style="" textContent="" redundantTag="无子节点" />
                                    <mt-view reactId="59" id="" class="c5a8b-coupon-info" style="" textContent="">
                                        <mt-view reactId="43" id="" class="c5a8b-line-1" style="" textContent="" redundantTag="不可见节点,无子节点" />
                                        <mt-view reactId="49" id="" class="c5a8b-line-2" style="" textContent="">
                                            <mt-view reactId="45" id="" class="c5a8b-line-2-row-1" style="" textContent="" redundantTag="无子节点" />
                                            <mt-view reactId="47" id="" class="c5a8b-line-2-row-2" style="" textContent="" redundantTag="不可见节点,无子节点" />
                                        </mt-view>
                                        <mt-view reactId="53" id="" class="c5a8b-line-3" style="" textContent="" redundantTag="无子节点" />
                                        <mt-view reactId="55" id="" class="c5a8b-line-4" style="" textContent="" redundantTag="无子节点" />
                                        <mt-view reactId="57" id="" class="c5a8b-line-5" style="" textContent="" redundantTag="无子节点" />
                                    </mt-view>
                                    <mt-view reactId="63" id="" class="c5a8b-btn" style="" textContent="" redundantTag="不可见节点,无子节点" />
                                </mt-view>
                            <//packages/explosive-product/components/bone-page/components/coupon-card/index>
                            </packages/explosive-product/components/bone-page/components/coupon-card/index reactId="97" id="" class="" style="" textContent="" redundantTag="无样式自定义组件外壳节点,仅有一个子节点">
                                <mt-view reactId="95" id="" class="c5a8b-coupon-content" style="" textContent="">
                                    <mt-view reactId="69" id="" class="c5a8b-coupon-image-warp" style="" textContent="" redundantTag="无子节点" />
                                    <mt-view reactId="89" id="" class="c5a8b-coupon-info" style="" textContent="">
                                        <mt-view reactId="73" id="" class="c5a8b-line-1" style="" textContent="" redundantTag="不可见节点,无子节点" />
                                        <mt-view reactId="79" id="" class="c5a8b-line-2" style="" textContent="">
                                            <mt-view reactId="75" id="" class="c5a8b-line-2-row-1" style="" textContent="" redundantTag="无子节点" />
                                            <mt-view reactId="77" id="" class="c5a8b-line-2-row-2" style="" textContent="" redundantTag="不可见节点,无子节点" />
                                        </mt-view>
                                        <mt-view reactId="83" id="" class="c5a8b-line-3" style="" textContent="" redundantTag="无子节点" />
                                        <mt-view reactId="85" id="" class="c5a8b-line-4" style="" textContent="" redundantTag="无子节点" />
                                        <mt-view reactId="87" id="" class="c5a8b-line-5" style="" textContent="" redundantTag="无子节点" />
                                    </mt-view>
                                    <mt-view reactId="93" id="" class="c5a8b-btn" style="" textContent="" redundantTag="不可见节点,无子节点" />
                                </mt-view>
                            <//packages/explosive-product/components/bone-page/components/coupon-card/index>
                            </packages/explosive-product/components/bone-page/components/coupon-card/index reactId="127" id="" class="" style="" textContent="" redundantTag="无样式自定义组件外壳节点,仅有一个子节点">
                                <mt-view reactId="125" id="" class="c5a8b-coupon-content" style="" textContent="">
                                    <mt-view reactId="99" id="" class="c5a8b-coupon-image-warp" style="" textContent="" redundantTag="无子节点" />
                                    <mt-view reactId="119" id="" class="c5a8b-coupon-info" style="" textContent="">
                                        <mt-view reactId="103" id="" class="c5a8b-line-1" style="" textContent="" redundantTag="不可见节点,无子节点" />
                                        <mt-view reactId="109" id="" class="c5a8b-line-2" style="" textContent="">
                                            <mt-view reactId="105" id="" class="c5a8b-line-2-row-1" style="" textContent="" redundantTag="无子节点" />
                                            <mt-view reactId="107" id="" class="c5a8b-line-2-row-2" style="" textContent="" redundantTag="不可见节点,无子节点" />
                                        </mt-view>
                                        <mt-view reactId="113" id="" class="c5a8b-line-3" style="" textContent="" redundantTag="无子节点" />
                                        <mt-view reactId="115" id="" class="c5a8b-line-4" style="" textContent="" redundantTag="无子节点" />
                                        <mt-view reactId="117" id="" class="c5a8b-line-5" style="" textContent="" redundantTag="无子节点" />
                                    </mt-view>
                                    <mt-view reactId="123" id="" class="c5a8b-btn" style="" textContent="" redundantTag="不可见节点,无子节点" />
                                </mt-view>
                            <//packages/explosive-product/components/bone-page/components/coupon-card/index>
                            <mt-view reactId="129" id="" class="c9276-btn" style="" textContent="" redundantTag="无子节点" />
                        </mt-view>
                        <mt-view reactId="257" id="" class="c9276-merchant" style="" textContent="">
                            </packages/explosive-product/components/bone-page/components/merchant-card/index reactId="159" id="" class="" style="" textContent="" redundantTag="无样式自定义组件外壳节点,仅有一个子节点">
                                <mt-view reactId="157" id="" class="c23e6-merchant-card" style="" textContent="">
                                    <mt-view reactId="135" id="" class="c23e6-poi-image-warp" style="" textContent="" redundantTag="无子节点" />
                                    <mt-view reactId="155" id="" class="c23e6-poi-info" style="" textContent="">
                                        <mt-view reactId="137" id="" class="c23e6-line-1" style="" textContent="" redundantTag="无子节点" />
                                        <mt-view reactId="145" id="" class="c23e6-line-2" style="" textContent="">
                                            <mt-view reactId="139" id="" class="c23e6-line-2-row-1" style="" textContent="" redundantTag="无子节点" />
                                            <mt-view reactId="143" id="" class="c23e6-line-2-row-2" style="" textContent="" redundantTag="无子节点" />
                                        </mt-view>
                                        <mt-view reactId="147" id="" class="c23e6-line-3" style="" textContent="" redundantTag="不可见节点,无子节点" />
                                        <mt-view reactId="149" id="" class="c23e6-line-4" style="" textContent="" redundantTag="不可见节点,无子节点" />
                                        <mt-view reactId="153" id="" class="c23e6-line-5" style="" textContent="" redundantTag="不可见节点,无子节点" />
                                    </mt-view>
                                </mt-view>
                            <//packages/explosive-product/components/bone-page/components/merchant-card/index>
                            <mt-view reactId="163" id="" class="c9276-line-1" style="" textContent="" redundantTag="无子节点" />
                            </packages/explosive-product/components/bone-page/components/coupon-card/index reactId="193" id="" class="" style="" textContent="" redundantTag="无样式自定义组件外壳节点,屏外节点,仅有一个子节点">
                                <mt-view reactId="189" id="" class="c5a8b-coupon-content" style="" textContent="" redundantTag="屏外节点">
                                    <mt-view reactId="165" id="" class="c5a8b-coupon-image-warp" style="" textContent="" redundantTag="屏外节点,无子节点" />
                                    <mt-view reactId="185" id="" class="c5a8b-coupon-info" style="" textContent="" redundantTag="屏外节点">
                                        <mt-view reactId="167" id="" class="c5a8b-line-1" style="" textContent="" redundantTag="不可见节点,屏外节点,无子节点" />
                                        <mt-view reactId="175" id="" class="c5a8b-line-2" style="" textContent="" redundantTag="屏外节点">
                                            <mt-view reactId="169" id="" class="c5a8b-line-2-row-1" style="" textContent="" redundantTag="屏外节点,无子节点" />
                                            <mt-view reactId="173" id="" class="c5a8b-line-2-row-2" style="" textContent="" redundantTag="不可见节点,屏外节点,无子节点" />
                                        </mt-view>
                                        <mt-view reactId="177" id="" class="c5a8b-line-3" style="" textContent="" redundantTag="屏外节点,无子节点" />
                                        <mt-view reactId="179" id="" class="c5a8b-line-4" style="" textContent="" redundantTag="屏外节点,无子节点" />
                                        <mt-view reactId="183" id="" class="c5a8b-line-5" style="" textContent="" redundantTag="屏外节点,无子节点" />
                                    </mt-view>
                                    <mt-view reactId="187" id="" class="c5a8b-btn" style="" textContent="" redundantTag="不可见节点,屏外节点,无子节点" />
                                </mt-view>
                            <//packages/explosive-product/components/bone-page/components/coupon-card/index>
                            </packages/explosive-product/components/bone-page/components/coupon-card/index reactId="223" id="" class="" style="" textContent="" redundantTag="无样式自定义组件外壳节点,屏外节点,仅有一个子节点">
                                <mt-view reactId="219" id="" class="c5a8b-coupon-content" style="" textContent="" redundantTag="屏外节点">
                                    <mt-view reactId="195" id="" class="c5a8b-coupon-image-warp" style="" textContent="" redundantTag="屏外节点,无子节点" />
                                    <mt-view reactId="215" id="" class="c5a8b-coupon-info" style="" textContent="" redundantTag="屏外节点">
                                        <mt-view reactId="197" id="" class="c5a8b-line-1" style="" textContent="" redundantTag="不可见节点,屏外节点,无子节点" />
                                        <mt-view reactId="205" id="" class="c5a8b-line-2" style="" textContent="" redundantTag="屏外节点">
                                            <mt-view reactId="199" id="" class="c5a8b-line-2-row-1" style="" textContent="" redundantTag="屏外节点,无子节点" />
                                            <mt-view reactId="203" id="" class="c5a8b-line-2-row-2" style="" textContent="" redundantTag="不可见节点,屏外节点,无子节点" />
                                        </mt-view>
                                        <mt-view reactId="207" id="" class="c5a8b-line-3" style="" textContent="" redundantTag="屏外节点,无子节点" />
                                        <mt-view reactId="209" id="" class="c5a8b-line-4" style="" textContent="" redundantTag="屏外节点,无子节点" />
                                        <mt-view reactId="213" id="" class="c5a8b-line-5" style="" textContent="" redundantTag="屏外节点,无子节点" />
                                    </mt-view>
                                    <mt-view reactId="217" id="" class="c5a8b-btn" style="" textContent="" redundantTag="不可见节点,屏外节点,无子节点" />
                                </mt-view>
                            <//packages/explosive-product/components/bone-page/components/coupon-card/index>
                            </packages/explosive-product/components/bone-page/components/coupon-card/index reactId="253" id="" class="" style="" textContent="" redundantTag="无样式自定义组件外壳节点,屏外节点,仅有一个子节点">
                                <mt-view reactId="249" id="" class="c5a8b-coupon-content" style="" textContent="" redundantTag="屏外节点">
                                    <mt-view reactId="225" id="" class="c5a8b-coupon-image-warp" style="" textContent="" redundantTag="屏外节点,无子节点" />
                                    <mt-view reactId="245" id="" class="c5a8b-coupon-info" style="" textContent="" redundantTag="屏外节点">
                                        <mt-view reactId="227" id="" class="c5a8b-line-1" style="" textContent="" redundantTag="不可见节点,屏外节点,无子节点" />
                                        <mt-view reactId="235" id="" class="c5a8b-line-2" style="" textContent="" redundantTag="屏外节点">
                                            <mt-view reactId="229" id="" class="c5a8b-line-2-row-1" style="" textContent="" redundantTag="屏外节点,无子节点" />
                                            <mt-view reactId="233" id="" class="c5a8b-line-2-row-2" style="" textContent="" redundantTag="不可见节点,屏外节点,无子节点" />
                                        </mt-view>
                                        <mt-view reactId="237" id="" class="c5a8b-line-3" style="" textContent="" redundantTag="屏外节点,无子节点" />
                                        <mt-view reactId="239" id="" class="c5a8b-line-4" style="" textContent="" redundantTag="屏外节点,无子节点" />
                                        <mt-view reactId="243" id="" class="c5a8b-line-5" style="" textContent="" redundantTag="屏外节点,无子节点" />
                                    </mt-view>
                                    <mt-view reactId="247" id="" class="c5a8b-btn" style="" textContent="" redundantTag="不可见节点,屏外节点,无子节点" />
                                </mt-view>
                            <//packages/explosive-product/components/bone-page/components/coupon-card/index>
                            <mt-view reactId="255" id="" class="c9276-btn" style="" textContent="" redundantTag="屏外节点,无子节点" />
                        </mt-view>
                    </mt-view>
                <//packages/explosive-product/components/bone-page/index>
            </mt-view>
        </mt-view>
    </mt-view>
</com.meituan.msc.render.rn.n>
```