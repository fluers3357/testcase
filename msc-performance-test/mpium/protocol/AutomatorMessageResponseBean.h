#import <Foundation/Foundation.h>

NS_ASSUME_NONNULL_BEGIN

/**
 * 消息响应标准bean
 */
@interface AutomatorMessageResponseBean : NSObject

/**
 * 消息id，由mpium生成。自动化测试过程中由该id控制消息流转
 */
@property (nonatomic, copy) NSString *id;

/**
 * 自定义返回值
 */
@property (nonatomic, strong) NSDictionary *result;

/**
 * 从JSON字典创建响应对象
 * @param dictionary JSON字典
 * @return 响应对象
 */
+ (instancetype)fromDictionary:(NSDictionary *)dictionary;

/**
 * 将响应对象转换为JSON字典
 * @return JSON字典
 */
- (NSDictionary *)toDictionary;

@end

NS_ASSUME_NONNULL_END