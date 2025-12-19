#!/usr/bin/env python3
# -*- coding: UTF-8 -*-
###########################################################################
# Copyright © 1998 - 2025 Tencent. All Rights Reserved.
###########################################################################
"""
Author: Tencent AI Arena Authors
"""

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

        "prt_tower": 0.01, # 推塔/守塔平衡

        "skill0_hit": 1.0,

    } # 作为一个基准

    # 技能范围判断
    SKILL_CONFIG = {
        # 距离阈值
        "safe_distance": 8000,
        "medium_distance": 5000,
        "close_distance": 4000,
    
        # 血量阈值
        "low_hp_threshold": 0.3,
        "medium_hp_threshold": 0.5,
        "high_hp_threshold": 0.7,
    
        # 技能权重
        "skill_importance": {
            1: 1.5,  
            2: 1.2,   
            3: 1.3,
            4: 1.4,
            5: 1.2,  
        },
    
        # CD估算用于去重 1技能7 2技能15->9(12),三技能40-20（30）
        "skill_cd_frames": {
            1: 210,
            2: 360,
            3: 900,
            4: 1800,
            5: 3600,
        },
}
    AFTER_KILL_CONFIG = {
        "early_stage_end": 5400,
        "mid_stage_end": 10800,

        "respawn_time": {
            "early": 0,   
            "mid": 750,                # 中期：25秒 = 750帧
            "late": 1200,              # 后期：40秒 = 1200帧
        },
        
        "phase_duration": {
            "mid": {
                "aggressive": 450,     # 中期激进期：15秒 = 450帧
                "conservative": 300,   # 中期保守期：10秒 = 300帧
            },
            "late": {
                "aggressive": 960,     # 后期激进期：32秒 = 960帧
                "conservative": 240,   # 后期保守期：8秒 = 240帧
            }
        },

        "reward_multipliers": {
            "mid_aggressive": {        # 中期激进期
                "push": 1.5,           # 推进类奖励 *1.5
                "defend": 0.7,         # 防守类奖励 *0.7
            },
            "mid_conservative": {      # 中期保守期
                "push": 1.0,           # 推进类奖励 *1.0
                "defend": 1.5,         # 防守类奖励 *1.5
            },
            "late_aggressive": {       # 后期激进期
                "push": 2.5,           # 推进类奖励 *2.5
                "defend": 0.8,         # 防守类奖励 *0.8
            },
            "late_conservative": {     # 后期保守期
                "push": 1.0,           # 推进类奖励 *1.0
                "defend": 1.8,         # 防守类奖励 *1.8
            }
        },
        
        # 触发条件
        "trigger_hp_threshold": 0.05,  # 己方血量>5%才触发
        
        # 奖励分类
        "push_rewards": [              # 推进推塔类奖励
            "forward",
            "tower_hp_point",
            "safe_tower_push",
            "prt_tower",
            "money", # 清线小兵有钱
        ],
        "defend_rewards": [            # 防守回血类奖励
            "hp_management",
            "hp_point",
            "safe_tower_safe",
        ],
    }

    # 动态奖励，测试帧为30fps/s
    # 格式: {frame_no_threshold: {reward_name: weight}}
    DYNAMIC_WEIGHT_STAGES = {
        0: {  # 前期 (0-5400帧，约0-180秒)  思想：前期重视发育，优先清线补刀，鼓励推进（出家门）
            "hp_point": 3.0,
            "tower_hp_point": 2.0,
            "money": 0.015,   
            "exp": 0.015,      
            "ep_rate": 0.01,
            "death": -2.5,    
            "kill": 1.0,
            "last_hit": 2.5, 
            "forward": 0.018, 
            # 技能释放，技能后期CD短，要更鼓励用
            "skill_usage": 0.2,       
            "skill_appropriate": 0.4,

            "hp_management": 0.5,  # 改为离散奖励了

            "safe_tower_push": 0.0,   # 推塔部分
            "safe_tower_safe": 0.005,   # 安全部分

            "prt_tower": 0.0,

            "skill0_hit": 1.5,
            "curr_stage": "early",
        },
        5400: {  # 中期 (5400-10800帧，约180-360秒) 思想：中期可以拿击杀，保证对拼成功率，保留一定的发育
            "hp_point": 2.5,   
            "tower_hp_point": 6.0, 
            "money": 0.008,
            "exp": 0.008,  
            "ep_rate": 0.0,     # 鲁班感觉蓝不太重要
            "death": -2.0,      # 少死，中期对拼要能打赢
            "kill": 1.5,    
            "last_hit": 0.4,
            "forward": 0.019,
                        
            "skill_usage": 0.25,       
            "skill_appropriate": 0.45,

            "hp_management": 0.75,  

            "safe_tower_push": 0.01,   # 推塔部分
            "safe_tower_safe": 0.006,   # 安全部分

            "prt_tower": 0.5,

            "skill0_hit": 1.75,
            "curr_stage": "mid",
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
            "skill_appropriate": 0.6,

            "hp_management": 0.5,  

            "safe_tower_push": 0.015,   # 推塔部分
            "safe_tower_safe": 0.01,   # 安全部分

            "prt_tower": 1.0,

            "skill0_hit": 1.9,
            "curr_stage": "late",
        }
    }    
    # 是否启用动态权重
    USE_DYNAMIC_WEIGHT = True 
    # 权重过渡的平滑系数（0-1之间，越大过渡越平滑）
    WEIGHT_SMOOTH_FACTOR = 0.3

    # 血量管理配置
    HP_MANAGEMENT_CONFIG = {
        # 血包刷新机制
        "first_blood_pack_frame": 1800,    # 第一个血包60秒刷新
        "blood_pack_cooldown_frame": 2250, # 后续血包75秒CD
    
        # 范围判定
        "blood_pack_range": 250,  
        "fountain_range": 500,    
    
        # 血量阈值
        "critical_hp": 0.20,  # 极度危险（20%以下）
        "low_hp": 0.70,       # 低血量（70%以下）
    }

    # 安全推塔配置
    SAFE_TOWER_CONFIG = {
    # 检测范围（攻击范围）
    "check_range": 8000,

    # 可接受的血量交换比例（自身血量损失 / 塔血量损失）
    "acceptable_hp_loss_ratio": 1.2,  # 自身掉血1.2倍塔血,认为是换血
}
    PRT_TOWER_CONFIG = {
    "check_range": 8000,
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
    INIT_LEARNING_RATE_START = 1e-4
    TARGET_LR = 8e-5
    TARGET_STEP = 5000
    BETA_START = 0.01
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
