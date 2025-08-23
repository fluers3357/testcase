#import <Foundation/Foundation.h>

NS_ASSUME_NONNULL_BEGIN

/**
 * 接收消息标准类
 */
@interface AutomatorMessageBean : NSObject

/**
 * 消息id，由mpium生成。自动化测试过程中由该id控制消息流转
 */
@property (nonatomic, copy) NSString *id;

/**
 * 指令名称
 */
@property (nonatomic, copy) NSString *method;

/**
 * 消息来源容器，例如msc、knb，标明由特定容器处理消息
 */
@property (nonatomic, copy) NSString *sourceFrom;

/**
 * 自定义消息参数
 */
@property (nonatomic, strong) NSDictionary *params;

/**
 * 从JSON字典创建消息对象
 * @param dictionary JSON字典
 * @return 消息对象
 */
+ (instancetype)fromDictionary:(NSDictionary *)dictionary;

/**
 * 将消息对象转换为JSON字典
 * @return JSON字典
 */
- (NSDictionary *)toDictionary;

@end

NS_ASSUME_NONNULL_END
