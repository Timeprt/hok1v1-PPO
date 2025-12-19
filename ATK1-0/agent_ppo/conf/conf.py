#!/usr/bin/env python3
# -*- coding: UTF-8 -*-
###########################################################################
# Copyright © 1998 - 2025 Tencent. All Rights Reserved.
###########################################################################
"""
Author: Tencent AI Arena Authors
"""
'''
记录10/24 对照测试 -08
    teacher改为2-2 -训练效果持续走低
    -0930
    改为2-1


'''

class GameConfig:
    # Set the weight of each reward item and use it in reward_manager
    # 设置各个回报项的权重，在reward_manager中使用
    REWARD_WEIGHT_DICT = {
        "hp_point": 3,  # 3
        "tower_hp_point": 6.0,  #5.0
        "money": 0.007, #0.006
        "exp": 0.007,  #0.006
        "ep_rate": 0.09, #0.75
        "death": -2.8, #-2.5
        "kill": -0.6,   #-0.6（初始值）
        "last_hit": 0.85, #0.5（初始值）
        "forward": 0.02,  #0.01

        # 鼓励技能释放
        "skill_usage": 0.2,        # 释放任何技能的基础奖励
        "skill_appropriate": 0.4,  # 合适时机释放的额外奖励

        "hp_management": 0.0,  # 血量管理

        "safe_tower_push": 0.005,   # 推塔部分
        "safe_tower_safe": 0.005,   # 安全部分

    } # 作为一个基准

    # 技能范围判断
    SKILL_CONFIG = {
    # 距离阈值
    "safe_distance": 800,
    "medium_distance": 500,
    "close_distance": 300,
    
    # 血量阈值
    "low_hp_threshold": 0.3,
    "medium_hp_threshold": 0.5,
    "high_hp_threshold": 0.7,
    
    # 技能权重
    "skill_importance": {
        1: 1.5,  
        2: 1.2,   
        3: 1.3,  
    },
    
    # CD估算用于去重 1技能7 2技能15->9(12),三技能40-20（30）
    "skill_cd_frames": {
        1: 210,
        2: 360,
        3: 900,
    },
}


    # 动态奖励，测试帧为30fps/s
    # 格式: {frame_no_threshold: {reward_name: weight}}
    DYNAMIC_WEIGHT_STAGES = {
        0: {  # 前期 (0-5400帧，约0-180秒)  思想：前期重视发育，优先清线补刀，鼓励推进（出家门）
            "hp_point": 3.0,
            "tower_hp_point": 6.0,
            "money": 0.01,   
            "exp": 0.01,      
            "ep_rate": 0.01,
            "death": -2.5,    
            "kill": 1.0,
            "last_hit": 1.5, 
            "forward": 0.018, 
            # 技能释放，技能后期CD短，要更鼓励用
            "skill_usage": 0.2,       
            "skill_appropriate": 0.4,

            "hp_management": 0.001,  # 前期没那么重要

            "safe_tower_push": 0.0,   # 推塔部分
            "safe_tower_safe": 0.005,   # 安全部分
        },
        5400: {  # 中期 (5400-10800帧，约180-360秒) 思想：中期可以拿击杀，保证对拼成功率，保留一定的发育
            "hp_point": 2.5,   
            "tower_hp_point": 7.0, 
            "money": 0.008,
            "exp": 0.008,  
            "ep_rate": 0.0,     # 鲁班感觉蓝不太重要
            "death": -2.0,      # 少死，中期对拼要能打赢
            "kill": 1.5,    
            "last_hit": 0.4,
            "forward": 0.019,
                        
            "skill_usage": 0.25,       
            "skill_appropriate": 0.45,

            "hp_management": 0.0,  

            "safe_tower_push": 0.01,   # 推塔部分
            "safe_tower_safe": 0.006,   # 安全部分
        },
        10800: {  # 后期 (10800帧以后，约360秒后) 保活，优先推塔
            "hp_point": 3.0,   
            "tower_hp_point": 8.0,  
            "money": 0.003,    
            "exp": 0.003,      
            "ep_rate": 0.01,
            "death": -2.5, 
            "kill": 1.0,      
            "last_hit": 0.0,    
            "forward": 0.021,
                       
            "skill_usage": 0.15,       
            "skill_appropriate": 0.5,

            "hp_management": 0.0,  

            "safe_tower_push": 0.015,   # 推塔部分
            "safe_tower_safe": 0.01,   # 安全部分
        }
    }    
    # 是否启用动态权重
    USE_DYNAMIC_WEIGHT = True 
    # 权重过渡的平滑系数（0-1之间，越大过渡越平滑）
    WEIGHT_SMOOTH_FACTOR = 0.3

    # 血量管理配置
    HP_MANAGEMENT_CONFIG = {
        # 血量阈值
        "critical_hp": 0.4,
        "low_hp": 0.6,
        "safe_hp": 0.8,
    
        # 血量劣势阈值
        "hp_disadvantage": 0.4,
    
        # 距离阈值
        "tower_safe_distance": 1000,
        "fountain_distance": 500,
        "blood_pack_distance": 200,
    
        # 战术判断
        "can_kill_hp_threshold": 0.3,
        "minion_push_count": 1,  # 小兵推塔阈值
}

    # 安全推塔配置
    SAFE_TOWER_CONFIG = {
    # 检测范围（攻击范围）
    "check_range": 800,

    # 可接受的血量交换比例（自身血量损失 / 塔血量损失）
    "acceptable_hp_loss_ratio": 1.2,  # 自身掉血1.2倍塔血,认为是换血
}

    # Time decay factor, used in reward_manager
    # 时间衰减因子，在reward_manager中使用
    TIME_SCALE_ARG = 0
    # Model save interval configuration, used in workflow
    # 模型保存间隔配置，在workflow中使用
    MODEL_SAVE_INTERVAL = 1800


# Dimension configuration, used when building the model
# 维度配置，构建模型时使用
class DimConfig:
    DIM_OF_SOLDIER_1_10 = [18, 18, 18, 18]
    DIM_OF_SOLDIER_11_20 = [18, 18, 18, 18]
    DIM_OF_ORGAN_1_2 = [18, 18]
    DIM_OF_ORGAN_3_4 = [18, 18]
    DIM_OF_HERO_FRD = [235]
    DIM_OF_HERO_EMY = [235]
    DIM_OF_HERO_MAIN = [14]
    DIM_OF_GLOBAL_INFO = [25]


# Configuration related to model and algorithms used
# 模型和算法使用的相关配置
class Config:
    NETWORK_NAME = "network"
    LSTM_TIME_STEPS = 16
    LSTM_UNIT_SIZE = 512
    DATA_SPLIT_SHAPE = [
        810,
        1,
        1,
        1,
        1,
        1,
        1,
        1,
        1,
        12,
        16,
        16,
        16,
        16,
        9,
        1,
        1,
        1,
        1,
        1,
        1,
        1,
        LSTM_UNIT_SIZE,
        LSTM_UNIT_SIZE,
    ]
    SERI_VEC_SPLIT_SHAPE = [(725,), (85,)]
    INIT_LEARNING_RATE_START = 1e-3
    TARGET_LR = 1e-4
    TARGET_STEP = 5000
    BETA_START = 0.025
    LOG_EPSILON = 1e-6
    LABEL_SIZE_LIST = [12, 16, 16, 16, 16, 9]
    IS_REINFORCE_TASK_LIST = [
        True,
        True,
        True,
        True,
        True,
        True,
    ]

    CLIP_PARAM = 0.2

    MIN_POLICY = 0.00001

    TARGET_EMBED_DIM = 32

    data_shapes = [
        [(725 + 85) * 16],
        [16],
        [16],
        [16],
        [16],
        [16],
        [16],
        [16],
        [16],
        [192],
        [256],
        [256],
        [256],
        [256],
        [144],
        [16],
        [16],
        [16],
        [16],
        [16],
        [16],
        [16],
        [512],
        [512],
    ]

    LEGAL_ACTION_SIZE_LIST = LABEL_SIZE_LIST.copy()
    LEGAL_ACTION_SIZE_LIST[-1] = LEGAL_ACTION_SIZE_LIST[-1] * LEGAL_ACTION_SIZE_LIST[0]

    GAMMA = 0.995
    LAMDA = 0.95

    USE_GRAD_CLIP = True
    GRAD_CLIP_RANGE = 0.5

    # The input dimension of samples on the learner from Reverb varies depending on the algorithm used.
    # For instance, the dimension for ppo is 15584,
    # learner上reverb样本的输入维度, 注意不同的算法维度不一样, 比如示例代码中ppo的维度是15584
    # **注意**，此项必须正确配置，应该与definition.py中的NumpyData2SampleData函数数据对齐，否则可能报样本维度错误
    SAMPLE_DIM = sum(DATA_SPLIT_SHAPE[:-2]) * LSTM_TIME_STEPS + sum(DATA_SPLIT_SHAPE[-2:])
