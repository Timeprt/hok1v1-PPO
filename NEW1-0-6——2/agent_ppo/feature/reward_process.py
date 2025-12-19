#!/usr/bin/env python3
# -*- coding: UTF-8 -*-
###########################################################################
# Copyright © 1998 - 2025 Tencent. All Rights Reserved.
###########################################################################
"""
Author: Tencent AI Arena Authors
"""


import math
import os
from agent_ppo.conf.conf import GameConfig
from agent_ppo.feature.hp_manager import HPManager
from agent_ppo.feature.safe_tower import SafeTowerManager
from agent_ppo.feature.prt_tower import ProtectTowerManager


# Used to record various reward information
# 用于记录各个奖励信息
class RewardStruct:
    def __init__(self, m_weight=0.0):
        self.cur_frame_value = 0.0
        self.last_frame_value = 0.0
        self.value = 0.0
        self.weight = m_weight
        self.min_value = -1
        self.is_first_arrive_center = True
      

# Used to initialize various reward information
# 用于初始化各个奖励信息
def init_calc_frame_map():
    calc_frame_map = {}
    for key, weight in GameConfig.REWARD_WEIGHT_DICT.items():
        calc_frame_map[key] = RewardStruct(weight)
    return calc_frame_map


class GameRewardManager:
    def __init__(self, main_hero_runtime_id,logger=None, monitor=None):
        self.main_hero_player_id = main_hero_runtime_id
        self.main_hero_camp = -1
        self.main_hero_hp = -1
        self.main_hero_organ_hp = -1
        self.m_reward_value = {}
        self.m_last_frame_no = -1
        self.m_cur_calc_frame_map = init_calc_frame_map()
        self.m_main_calc_frame_map = init_calc_frame_map()
        self.m_enemy_calc_frame_map = init_calc_frame_map()
        self.m_init_calc_frame_map = {}
        self.time_scale_arg = GameConfig.TIME_SCALE_ARG
        self.m_main_hero_config_id = -1
        self.m_each_level_max_exp = {}
        self.monitor=monitor

        # [DEBUG ADD] 初始化用于记录技能使用次数的字典
        self.debug_last_slot_times = {}

        # 记录当前使用的权重阶段
        self.current_weight_stage = 0
        # 缓存当前权重，避免重复计算
        self.cached_weights = GameConfig.REWARD_WEIGHT_DICT.copy()

        # 技能使用新增
        # 技能使用追踪
        self.last_skill_usage = {}  # {skill_id: frame_no}
        self.current_frame_no = 0
        self.last_hit_hero_times = {}

        self.logger = logger  # 保存logger
        self._skill_debug_enabled = False  # 控制是否输出技能调试信息

        # 闪现追踪
        self.flash_tracking = {
            "used": False,               # 是否刚使用了闪现
            "pre_hero_pos": None,        # 闪现前己方位置
            "pre_enemy_pos": None,       # 闪现前敌方位置
            "pre_distance": 0,           # 闪现前距离
            "frame_no": -1,              # 使用闪现的帧号
        }

        # hp_manager部分
        self.hp_manager = HPManager(logger=logger)
        # safe_tower部分
        self.safe_tower_manager = SafeTowerManager(logger=logger)
        # prt_tower部分
        self.prt_tower_manager = ProtectTowerManager(logger=logger)

    # Used to initialize the maximum experience value for each agent level
    # 用于初始化智能体各个等级的最大经验值
    def init_max_exp_of_each_hero(self):
        self.m_each_level_max_exp.clear()
        self.m_each_level_max_exp[1] = 160
        self.m_each_level_max_exp[2] = 298
        self.m_each_level_max_exp[3] = 446
        self.m_each_level_max_exp[4] = 524
        self.m_each_level_max_exp[5] = 613
        self.m_each_level_max_exp[6] = 713
        self.m_each_level_max_exp[7] = 825
        self.m_each_level_max_exp[8] = 950
        self.m_each_level_max_exp[9] = 1088
        self.m_each_level_max_exp[10] = 1240
        self.m_each_level_max_exp[11] = 1406
        self.m_each_level_max_exp[12] = 1585
        self.m_each_level_max_exp[13] = 1778
        self.m_each_level_max_exp[14] = 1984
    
    # 根据当前帧数获取动态权重
    def get_dynamic_weights(self, frame_no):

        if not GameConfig.USE_DYNAMIC_WEIGHT:
            return GameConfig.REWARD_WEIGHT_DICT
    
        # 获取所有阶段的帧数阈值，并排序
        stage_frames = sorted(GameConfig.DYNAMIC_WEIGHT_STAGES.keys())
        
        # 找到当前应该使用的阶段
        current_stage_idx = 0
        for i, threshold in enumerate(stage_frames):
            if frame_no >= threshold:
                current_stage_idx = i
            else:
                break
    
        current_stage_frame = stage_frames[current_stage_idx]
        current_weights = GameConfig.DYNAMIC_WEIGHT_STAGES[current_stage_frame]
    
        # 如果不是最后一个阶段，且启用了平滑过渡
        if current_stage_idx < len(stage_frames) - 1 and GameConfig.WEIGHT_SMOOTH_FACTOR > 0:
            next_stage_frame = stage_frames[current_stage_idx + 1]
            next_weights = GameConfig.DYNAMIC_WEIGHT_STAGES[next_stage_frame]
        
            # 计算当前阶段的进度 (0-1之间)
            stage_duration = next_stage_frame - current_stage_frame
            stage_progress = min((frame_no - current_stage_frame) / stage_duration, 1.0)
        
            # 应用平滑系数
            smooth_progress = stage_progress * GameConfig.WEIGHT_SMOOTH_FACTOR
        
            # 线性插值计算过渡权重
            interpolated_weights = {}
            for key in current_weights.keys():
                current_val = current_weights[key]
                next_val = next_weights.get(key, current_val)
                interpolated_weights[key] = current_val + (next_val - current_val) * smooth_progress
        
            return interpolated_weights
    
        return current_weights
    # 更新奖励权重到calc_frame_map
    def update_reward_weights(self, frame_no):
       
        new_weights = self.get_dynamic_weights(frame_no)
        # 更新缓存
        self.cached_weights = new_weights
    
        # 更新所有reward_struct的权重
        for reward_name, reward_struct in self.m_cur_calc_frame_map.items():
            if reward_name in new_weights:
                reward_struct.weight = new_weights[reward_name]

    # debug
    def debug_skill_mapping(self, frame_data, frame_no):
        """
        调试方法：检测 usedTimes 变化并输出日志
        """
        hero_states = frame_data.get("hero_states", [])
        for hero in hero_states:
            # 只检测主控英雄
            if hero.get("player_id") != self.main_hero_player_id:
                continue

            skill_state = hero.get("skill_state", {})
            slot_states = skill_state.get("slot_states", [])

            for slot in slot_states:
                slot_type = slot.get("slot_type", "Unknown")
                # 获取当前帧的累计使用次数
                current_times = slot.get("usedTimes", 0)
                
                # 获取上一帧的次数（如果没有记录，默认为当前次数，避免刚开始就报错）
                last_times = self.debug_last_slot_times.get(slot_type, current_times)

                # 如果次数增加了，说明刚才释放了这个技能
                if current_times > last_times:
                    pass
                    # self.logger.info(f">>> [SKILL_TRIGGER] Frame:{frame_no} | Slot:{slot_type} | Times:{last_times}->{current_times}")

                # 更新记录
                self.debug_last_slot_times[slot_type] = current_times


    def result(self, frame_data):
        # self.init_max_exp_of_each_hero()
        # self.frame_data_process(frame_data)
        # self.get_reward(frame_data, self.m_reward_value)

        # frame_no = frame_data["frameNo"]
        # if self.time_scale_arg > 0:
        #     for key in self.m_reward_value:
        #         self.m_reward_value[key] *= math.pow(0.6, 1.0 * frame_no / self.time_scale_arg)

        # return self.m_reward_value

        self.init_max_exp_of_each_hero()
        # 获取当前帧号并更新权重
        frame_no = frame_data["frameNo"]
        # self.logger.info(f"当前帧frame_no：{frame_no}")
        logger = self.logger
        # ------------------debug---------------
        self.debug_skill_mapping(frame_data, frame_no)
        # logger.info("=========begin==========")
        # monitor_data_all = self.monitor.get_data()  # 获取整个字典
        # logger.info(f"Monitor.get_data()返回: {monitor_data_all}")

        # # 获取当前进程的数据
        # pid = os.getpid()  # 当前进程 PID
        # monitor_data = monitor_data_all.get(pid, {})
        # logger.info(f"当前进程 monitor_data: {monitor_data}")

        # # 遍历每个字段
        # for key, value in monitor_data.items():
        #     logger.info(f"Monitor_data字段: {key} = {value}")

        # logger.info("=========end==========")
        #  ------------------enddebug---------------
        self.current_frame_no = frame_no
        self.update_reward_weights(frame_no)
        
        self.frame_data_process(frame_data)
        self.get_reward(frame_data, self.m_reward_value)

        if self.time_scale_arg > 0:
            for key in self.m_reward_value:
                self.m_reward_value[key] *= math.pow(0.6, 1.0 * frame_no / self.time_scale_arg)

        return self.m_reward_value

    # Calculate the value of each reward item in each frame
    # 计算每帧的每个奖励子项的信息
    def set_cur_calc_frame_vec(self, cul_calc_frame_map, frame_data, camp):

        # Get both agents
        # 获取双方智能体
        main_hero, enemy_hero = None, None
        hero_list = frame_data["hero_states"]
        for hero in hero_list:
            hero_camp = hero["actor_state"]["camp"]
            if hero_camp == camp:
                main_hero = hero
            else:
                enemy_hero = hero
        main_hero_hp = main_hero["actor_state"]["hp"]
        main_hero_max_hp = main_hero["actor_state"]["max_hp"]
        main_hero_ep = main_hero["actor_state"]["values"]["ep"]
        main_hero_max_ep = main_hero["actor_state"]["values"]["max_ep"]

        # Get both defense towers
        # 获取双方防御塔
        main_tower, main_spring, enemy_tower, enemy_spring = None, None, None, None
        npc_list = frame_data["npc_states"]
        for organ in npc_list:
            organ_camp = organ["camp"]
            organ_subtype = organ["sub_type"]
            if organ_camp == camp:
                if organ_subtype == "ACTOR_SUB_TOWER":
                    main_tower = organ
                elif organ_subtype == "ACTOR_SUB_CRYSTAL":
                    main_spring = organ
            else:
                if organ_subtype == "ACTOR_SUB_TOWER":
                    enemy_tower = organ
                elif organ_subtype == "ACTOR_SUB_CRYSTAL":
                    enemy_spring = organ

        for reward_name, reward_struct in cul_calc_frame_map.items():
            reward_struct.last_frame_value = reward_struct.cur_frame_value
            # Money
            # 金钱
            if reward_name == "money":
                reward_struct.cur_frame_value = main_hero["moneyCnt"]
            # Health points
            # 生命值
            elif reward_name == "hp_point":
                reward_struct.cur_frame_value = math.sqrt(math.sqrt(1.0 * main_hero_hp / main_hero_max_hp))
            # Energy points
            # 法力值
            elif reward_name == "ep_rate":
                if main_hero_max_ep == 0 or main_hero_hp <= 0:
                    reward_struct.cur_frame_value = 0
                else:
                    reward_struct.cur_frame_value = main_hero_ep / float(main_hero_max_ep)
            # Kills
            # 击杀
            elif reward_name == "kill":
                reward_struct.cur_frame_value = main_hero["killCnt"]
            # Deaths
            # 死亡
            elif reward_name == "death":
                reward_struct.cur_frame_value = main_hero["deadCnt"]
            # Tower health points
            # 塔血量
            elif reward_name == "tower_hp_point":
                reward_struct.cur_frame_value = 1.0 * main_tower["hp"] / main_tower["max_hp"]
            # Last hit
            # 补刀
            elif reward_name == "last_hit":
                reward_struct.cur_frame_value = 0.0
                frame_action = frame_data["frame_action"]
                if "dead_action" in frame_action:
                    dead_actions = frame_action["dead_action"]
                    for dead_action in dead_actions:
                        if (
                            dead_action["killer"]["runtime_id"] == main_hero["actor_state"]["runtime_id"]
                            and dead_action["death"]["sub_type"] == "ACTOR_SUB_SOLDIER"
                        ):
                            reward_struct.cur_frame_value += 1.0
                        elif (
                            dead_action["killer"]["runtime_id"] == enemy_hero["actor_state"]["runtime_id"]
                            and dead_action["death"]["sub_type"] == "ACTOR_SUB_SOLDIER"
                        ):
                            reward_struct.cur_frame_value -= 1.0
            # Experience points
            # 经验值
            elif reward_name == "exp":
                reward_struct.cur_frame_value = self.calculate_exp_sum(main_hero)
            # Forward
            # 前进
            elif reward_name == "forward":
                reward_struct.cur_frame_value = self.calculate_forward(main_hero, main_tower, enemy_tower)
            
            elif reward_name == "skill0_hit":
                # 默认为 0
                reward_struct.cur_frame_value = 0.0
                
                # 获取技能状态
                skill_state = main_hero.get("skill_state", {})
                slot_states = skill_state.get("slot_states", [])
                
                # 遍历寻找 SLOT_SKILL_0
                for slot in slot_states:
                    if slot.get("slot_type") == "SLOT_SKILL_0":
                        # 直接读取累计命中次数
                        # get_reward 函数会自动处理 (我方-敌方) 的差值计算
                        reward_struct.cur_frame_value = slot.get("hitHeroTimes", 0)
                        break
        
        return main_hero, enemy_hero

    # Calculate the total amount of experience gained using agent level and current experience value
    # 用智能体等级和当前经验值，计算获得经验值的总量
    def calculate_exp_sum(self, this_hero_info):
        exp_sum = 0.0
        for i in range(1, this_hero_info["level"]):
            exp_sum += self.m_each_level_max_exp[i]
        exp_sum += this_hero_info["exp"]
        return exp_sum

    # Calculate the forward reward based on the distance between the agent and both defensive towers
    # 用智能体到双方防御塔的距离，计算前进奖励
    def calculate_forward(self, main_hero, main_tower, enemy_tower):
        main_tower_pos = (main_tower["location"]["x"], main_tower["location"]["z"])
        enemy_tower_pos = (enemy_tower["location"]["x"], enemy_tower["location"]["z"])
        hero_pos = (
            main_hero["actor_state"]["location"]["x"],
            main_hero["actor_state"]["location"]["z"],
        )
        forward_value = 0
        dist_hero2emy = math.dist(hero_pos, enemy_tower_pos)
        dist_main2emy = math.dist(main_tower_pos, enemy_tower_pos)
        if main_hero["actor_state"]["hp"] / main_hero["actor_state"]["max_hp"] > 0.5 and dist_hero2emy > dist_main2emy:
            forward_value = (dist_main2emy - dist_hero2emy) / dist_main2emy
        return forward_value

    def calculate_distance_between_heroes(self, main_hero, enemy_hero):
        """计算两个英雄之间的距离"""
        main_pos = (
            main_hero["actor_state"]["location"]["x"],
            main_hero["actor_state"]["location"]["z"],
        )
        enemy_pos = (
            enemy_hero["actor_state"]["location"]["x"],
            enemy_hero["actor_state"]["location"]["z"],
        )
        return math.dist(main_pos, enemy_pos)

    # 检测技能使用情况
    def detect_skill_from_action(self, frame_data):
        
        detected_skills = []
    
        hero_states = frame_data.get("hero_states", [])
    
        for hero in hero_states:
            # 只检测主英雄
            if hero.get("player_id") != self.main_hero_player_id:
                continue
        
            # 获取技能状态
            skill_state = hero.get("skill_state", {})
            slot_states = skill_state.get("slot_states", [])
        
            for slot_state in slot_states:
                slot_type = slot_state.get("slot_type", "")
                succ_used = slot_state.get("succUsedInFrame", 0)
            
                # 只关注1/2/3技能（不包括普攻和召唤师技能）
                if succ_used == 1:  # 本帧使用了技能
                    # 解析技能槽位
                    if slot_type == "SLOT_SKILL_1":
                        skill_slot = 1
                    elif slot_type == "SLOT_SKILL_2":
                        skill_slot = 2
                    elif slot_type == "SLOT_SKILL_3":
                        skill_slot = 3
                    elif slot_type == "SLOT_SKILL_4":  # 恢复键
                        skill_slot = 4
                    elif slot_type == "SLOT_SKILL_5":  # 闪现键
                        skill_slot = 5
                    else:
                        continue 
                
                    skill_config_id = slot_state.get("configId", 0)
                    detected_skills.append((skill_slot, skill_config_id))
    
        return detected_skills


    def check_skill_appropriate_unified(self, skill_slot, distance, main_hero, enemy_hero):
   
        cfg = GameConfig.SKILL_CONFIG
    
        # 计算血量比例
        main_hp_rate = main_hero["actor_state"]["hp"] / max(main_hero["actor_state"]["max_hp"], 1)
        enemy_hp_rate = enemy_hero["actor_state"]["hp"] / max(enemy_hero["actor_state"]["max_hp"], 1)
    
        # 计算血量优势
        hp_advantage = main_hp_rate - enemy_hp_rate
    
        score = 0.0
    
        if skill_slot == 1:
            # 1技能：中远距离poke技能
            # =============================    
            # 最佳距离：中等到安全距离
            if cfg["medium_distance"] < distance < cfg["safe_distance"]:
                score += 0.6  # 理想距离
            elif cfg["safe_distance"] <= distance < cfg["safe_distance"] * 1.5:
                score += 0.4  # 稍远但可以
            elif distance <= cfg["medium_distance"]:
                score += 0.2  # 太近了，有风险
            else:
                score -= 0.3  # 太远，浪费
            # 血量考虑
            if main_hp_rate > cfg["medium_hp_threshold"]:
                score += 0.2  # 血量健康，可以主动  
            # 敌人残血追击
            if enemy_hp_rate < cfg["low_hp_threshold"]:
                score += 0.3  # 追击残血  
            # 己方劣势时保持距离poke
            if hp_advantage < -0.2 and distance > cfg["medium_distance"]:
                score += 0.2
    
        elif skill_slot == 2:
            # 2技能：近身击退防御技能
            # =============================        
            # 最佳距离：近身
            if distance < cfg["close_distance"]:
                score += 0.8  # 完美距离，需要推开
            elif distance < cfg["medium_distance"]:
                score += 0.5  # 中等距离，可以预判
            else:
                score += 0.1  # 太远了       
            # 血量劣势时使用防御技能
            if hp_advantage < -0.1:
                score += 0.3  # 血量劣势，需要自保
            elif hp_advantage < -0.3:
                score += 0.5  # 严重劣势，关键技能      
            # 血量很低时保命
            if main_hp_rate < cfg["low_hp_threshold"]:
                score += 0.4  # 残血保命       
            # 如果距离远且血量优势，使用2技能就是浪费
            if distance > cfg["safe_distance"] and hp_advantage > 0.2:
                score -= 0.5
    
        elif skill_slot == 3:
            # 3技能：大招，范围伤害控制技能
            # =============================        
            # 距离考虑
            if cfg["medium_distance"] < distance < cfg["safe_distance"]:
                score += 0.5  # 理想距离
            elif distance <= cfg["medium_distance"]:
                score += 0.3  # 近距离也可以     
            # 追击残血
            if enemy_hp_rate < cfg["low_hp_threshold"]:
                score += 0.6  # 收割残血
            elif enemy_hp_rate < cfg["medium_hp_threshold"]:
                score += 0.3  # 压低血量        
            # 血量优势时压制
            if hp_advantage > 0.2 and main_hp_rate > cfg["medium_hp_threshold"]:
                score += 0.4  # 优势扩大
            # 控制区域（中等距离）
            if cfg["medium_distance"] < distance < cfg["safe_distance"] * 1.2:
                score += 0.2  # 控场
            # 不好的情况
            if main_hp_rate < cfg["low_hp_threshold"] and enemy_hp_rate > cfg["medium_hp_threshold"]:
                score -= 0.2  # 己方残血对面健康，大招可能打不死
            if distance > cfg["safe_distance"] * 1.5:
                score -= 0.5  # 太远，浪费大招
    
        # 限制分数范围
        score = max(-1.0, min(1.0, score))
    
        return score

    def check_heal_skill_appropriate(self, main_hero):
        """
        判断恢复键（SLOT_SKILL_4）使用是否合适
    
        """
        main_hp_rate = main_hero["actor_state"]["hp"] / max(main_hero["actor_state"]["max_hp"], 1)
    
        score = 0.0
        reason = ""
    
        # 情况1：满血使用（严重浪费）
        if main_hp_rate >= 0.99:
            score = -10.0
            reason = f"满血使用恢复键，严重浪费(HP={main_hp_rate:.0%})"
    
        # 情况2：血量>=70%使用（稍微早了点）
        elif main_hp_rate >= 0.70:
            score = 3.0
            reason = f"血量较高使用恢复键，可以(HP={main_hp_rate:.0%})"
    
        # 情况3：血量<70%使用（完美时机）
        else:
            score = 10.0
            reason = f"低血量使用恢复键，完美(HP={main_hp_rate:.0%})"

        return score

    def check_flash_skill_appropriate(self, main_hero, enemy_hero):
        """
        判断闪现键（SLOT_SKILL_5）使用是否合适
    
        这个方法在闪现使用的当帧被调用，记录闪现前的状态
        下一帧在calculate_skill_reward中计算实际效果
    
        """
        # 记录闪现前的位置
        main_pos = (
            main_hero["actor_state"]["location"]["x"],
            main_hero["actor_state"]["location"]["z"]
        )
        enemy_pos = (
            enemy_hero["actor_state"]["location"]["x"],
            enemy_hero["actor_state"]["location"]["z"]
        )
    
        distance = math.dist(main_pos, enemy_pos)
    
        # 记录闪现追踪信息
        self.flash_tracking = {
            "used": True,
            "pre_hero_pos": main_pos,
            "pre_enemy_pos": enemy_pos,
            "pre_distance": distance,
            "frame_no": self.current_frame_no,
        }
    
    def calculate_flash_reward(self, main_hero, enemy_hero):
        """
        计算闪现效果奖励（在闪现后的下一帧调用）
        """
        if not self.flash_tracking["used"]:
            return 0.0
    
        # 只在闪现后的下一帧计算
        if self.current_frame_no - self.flash_tracking["frame_no"] != 1:
            # 如果超过1帧，重置追踪
            if self.current_frame_no - self.flash_tracking["frame_no"] > 2:
                self.flash_tracking["used"] = False
            return 0.0
    
        # 获取当前位置
        current_hero_pos = (
            main_hero["actor_state"]["location"]["x"],
            main_hero["actor_state"]["location"]["z"]
        )
        current_enemy_pos = (
            enemy_hero["actor_state"]["location"]["x"],
            enemy_hero["actor_state"]["location"]["z"]
        )
    
        current_distance = math.dist(current_hero_pos, current_enemy_pos)
    
        # 计算距离变化（正数=拉近，负数=拉远）
        distance_change = self.flash_tracking["pre_distance"] - current_distance
    
        # 计算血量优势
        main_hp_rate = main_hero["actor_state"]["hp"] / max(main_hero["actor_state"]["max_hp"], 1)
        enemy_hp_rate = enemy_hero["actor_state"]["hp"] / max(enemy_hero["actor_state"]["max_hp"], 1)
        hp_advantage = main_hp_rate - enemy_hp_rate
    
        pre_distance = self.flash_tracking["pre_distance"]
    
        score = 0.0
        reason = ""
    
        # 情况1：血量优势 + 敌人在攻击范围外（追击闪现）
        if hp_advantage > 0.1 and pre_distance > 8000:
            # 应该朝敌人闪现（拉近距离）
            if distance_change > 0:  # 拉近了
                # 奖励 = 拉近距离 * 0.01
                score = distance_change * 0.01
                reason = f"血量优势追击闪现，拉近{distance_change:.0f}距离"
            else:  # 拉远了
                score = distance_change * 0.01  # 负数
                reason = f"血量优势应追击却反向闪现，拉远{-distance_change:.0f}距离"
    
        # 情况2：血量劣势 + 敌人在攻击范围内（逃跑闪现）
        elif hp_advantage < -0.1 and pre_distance <= 8000:
            # 应该远离敌人（拉远距离）
            if distance_change < 0:  # 拉远了
                # 奖励 = 拉远距离 * 0.01
                score = (-distance_change) * 0.01  # 转为正数
                reason = f"血量劣势逃跑闪现，拉远{-distance_change:.0f}距离"
            else:  # 拉近了
                score = -distance_change * 0.01  # 负数
                reason = f"血量劣势应逃跑却朝敌人闪现，拉近{distance_change:.0f}距离"
    
        # 情况3：其他情况（不太合适的闪现时机）
        else:
            score = -10.0
            reason = f"闪现时机不明确(优势{hp_advantage:.1%}, 距离{pre_distance:.0f})"
    
        # 重置追踪
        self.flash_tracking["used"] = False
    
        return score
    

    def calculate_skill_reward(self, frame_data, main_hero, enemy_hero):
        skill_rewards = {
            "skill_usage": 0.0,
            "skill_appropriate": 0.0,
        }
    
        # 0. 闪现效果奖励（保持原有逻辑）
        flash_effect_score = self.calculate_flash_reward(main_hero, enemy_hero)
        if flash_effect_score != 0:
            skill_rewards["skill_appropriate"] += flash_effect_score

        # ================== [修改核心] 1. 基于 hitHeroTimes 检测命中奖励 ==================
        hit_bonus = 0.0
        
        # 获取主英雄的技能状态列表
        # slot_state 数据结构包含: configId, slot_type, level, hitHeroTimes 等
        skill_state = main_hero.get("skill_state", {})
        slot_states = skill_state.get("slot_states", [])
        
        for slot in slot_states:
            slot_type = slot.get("slot_type", "")
            
            # 只处理 1, 2, 3 技能的命中逻辑
            if slot_type not in ["SLOT_SKILL_1", "SLOT_SKILL_2", "SLOT_SKILL_3"]:
                continue
            
            # 获取该槽位当前的累计命中英雄次数
            current_hit_times = slot.get("hitHeroTimes", 0)
            
            # 获取上一帧该槽位的记录（若无记录则默认当前值，避免初始化时误判）
            last_hit_times = self.last_hit_hero_times.get(slot_type, current_hit_times)
            
            # 判断命中：当前次数 > 上次记录次数
            if current_hit_times > last_hit_times:
                increment = current_hit_times - last_hit_times
                
                # 计算奖励：每次命中 +1.5
                # 设计思路：命中奖励(+1.5) > 空放惩罚(-0.5) => 净收益 +1.0
                bonus = 1.5 * increment
                hit_bonus += bonus
                
            
            # 更新该槽位的历史记录
            self.last_hit_hero_times[slot_type] = current_hit_times
            
        # 将命中奖励加入 skill_usage
        skill_rewards["skill_usage"] += hit_bonus


        # ================== [修改核心] 2. 检测技能释放并给予基础惩罚 (Cost) ==================
        # 使用 detect_skill_from_action 检测本帧哪些技能刚进入CD（即刚释放）
        detected_skills = self.detect_skill_from_action(frame_data)
    
        # 如果本帧没有释放任何技能，直接返回（保留刚才计算的命中奖励）
        if not detected_skills:
            return skill_rewards
    
        distance = self.calculate_distance_between_heroes(main_hero, enemy_hero)
        cfg = GameConfig.SKILL_CONFIG
    
        total_usage_penalty = 0.0
        total_appropriate_reward = 0.0
        skill_count = 0
    
        for skill_slot, skill_config_id in detected_skills:
            # CD 过滤逻辑，防止重复计算
            cd_frames = cfg["skill_cd_frames"].get(skill_slot, 300)
            last_use_frame = self.last_skill_usage.get(skill_config_id, -999999)
            if self.current_frame_no - last_use_frame <= cd_frames:
                continue 
        
            # 更新最后使用帧号
            self.last_skill_usage[skill_config_id] = self.current_frame_no
            
            # 获取技能重要性权重
            importance = cfg["skill_importance"].get(skill_slot, 1.0)
        
            # [惩罚逻辑] 只要释放技能，先给一个负分（模拟耗蓝/CD成本）
            # 只有当命中了（hit_bonus > 0），总分才会变成正的
            usage_penalty = -0.5 * importance
            total_usage_penalty += usage_penalty
            
            # [原有逻辑] 计算释放时机是否合适
            appropriate_score = 0.0
            if skill_slot in [1, 2, 3]:
                appropriate_score = self.check_skill_appropriate_unified(
                    skill_slot, distance, main_hero, enemy_hero
                )
            elif skill_slot == 4:
                appropriate_score = self.check_heal_skill_appropriate(main_hero)
            elif skill_slot == 5:
                self.check_flash_skill_appropriate(main_hero, enemy_hero)
                appropriate_score = 0.0
        
            appropriate_reward = appropriate_score * importance
            total_appropriate_reward += appropriate_reward
            skill_count += 1
        
        # 汇总奖励
        if skill_count > 0:
            # skill_usage = 命中奖励(正) + 平均释放惩罚(负)
            skill_rewards["skill_usage"] += (total_usage_penalty / skill_count)
            skill_rewards["skill_appropriate"] = total_appropriate_reward / skill_count
    
        return skill_rewards


    # Calculate the reward item information for both sides using frame data
    # 用帧数据来计算两边的奖励子项信息
    def frame_data_process(self, frame_data):
        main_camp, enemy_camp = -1, -1

        for hero in frame_data["hero_states"]:
            if hero["player_id"] == self.main_hero_player_id:
                main_camp = hero["actor_state"]["camp"]
                self.main_hero_camp = main_camp
            else:
                enemy_camp = hero["actor_state"]["camp"]
        # self.set_cur_calc_frame_vec(self.m_main_calc_frame_map, frame_data, main_camp)
        # self.set_cur_calc_frame_vec(self.m_enemy_calc_frame_map, frame_data, enemy_camp)
        main_hero, _ = self.set_cur_calc_frame_vec(self.m_main_calc_frame_map, frame_data, main_camp)
        enemy_hero, _ = self.set_cur_calc_frame_vec(self.m_enemy_calc_frame_map, frame_data, enemy_camp)
    
        # 缓存防御塔信息
        npc_list = frame_data.get("npc_states", [])
        main_tower, enemy_tower = None, None
    
        for npc in npc_list:
            if npc.get("sub_type") == "ACTOR_SUB_TOWER":
                if npc.get("camp") == main_camp:
                    main_tower = npc
                elif npc.get("camp") == enemy_camp:
                    enemy_tower = npc

        # 缓存供技能奖励使用
        self.cached_main_hero = main_hero
        self.cached_enemy_hero = enemy_hero
        # 缓存供血量管理使用
        self.cached_main_tower = main_tower  
        self.cached_enemy_tower = enemy_tower  


    # Use the values obtained in each frame to calculate the corresponding reward value
    # 用每一帧得到的奖励子项信息来计算对应的奖励值
    def get_reward(self, frame_data, reward_dict):
        reward_dict.clear()
        reward_sum, weight_sum = 0.0, 0.0
        for reward_name, reward_struct in self.m_cur_calc_frame_map.items():
            if reward_name == "hp_point":
                if (
                    self.m_main_calc_frame_map[reward_name].last_frame_value == 0.0
                    and self.m_enemy_calc_frame_map[reward_name].last_frame_value == 0.0
                ):
                    reward_struct.cur_frame_value = 0
                    reward_struct.last_frame_value = 0
                elif self.m_main_calc_frame_map[reward_name].last_frame_value == 0.0:
                    reward_struct.cur_frame_value = 0 - self.m_enemy_calc_frame_map[reward_name].cur_frame_value
                    reward_struct.last_frame_value = 0 - self.m_enemy_calc_frame_map[reward_name].last_frame_value
                elif self.m_enemy_calc_frame_map[reward_name].last_frame_value == 0.0:
                    reward_struct.cur_frame_value = self.m_main_calc_frame_map[reward_name].cur_frame_value - 0
                    reward_struct.last_frame_value = self.m_main_calc_frame_map[reward_name].last_frame_value - 0
                else:
                    reward_struct.cur_frame_value = (
                        self.m_main_calc_frame_map[reward_name].cur_frame_value
                        - self.m_enemy_calc_frame_map[reward_name].cur_frame_value
                    )
                    reward_struct.last_frame_value = (
                        self.m_main_calc_frame_map[reward_name].last_frame_value
                        - self.m_enemy_calc_frame_map[reward_name].last_frame_value
                    )
                reward_struct.value = reward_struct.cur_frame_value - reward_struct.last_frame_value
            elif reward_name == "ep_rate":
                reward_struct.cur_frame_value = self.m_main_calc_frame_map[reward_name].cur_frame_value
                reward_struct.last_frame_value = self.m_main_calc_frame_map[reward_name].last_frame_value
                if reward_struct.last_frame_value > 0:
                    reward_struct.value = reward_struct.cur_frame_value - reward_struct.last_frame_value
                else:
                    reward_struct.value = 0
            elif reward_name == "exp":
                main_hero = None
                for hero in frame_data["hero_states"]:
                    if hero["player_id"] == self.main_hero_player_id:
                        main_hero = hero
                if main_hero and main_hero["level"] >= 15:
                    reward_struct.value = 0
                else:
                    reward_struct.cur_frame_value = (
                        self.m_main_calc_frame_map[reward_name].cur_frame_value
                        - self.m_enemy_calc_frame_map[reward_name].cur_frame_value
                    )
                    reward_struct.last_frame_value = (
                        self.m_main_calc_frame_map[reward_name].last_frame_value
                        - self.m_enemy_calc_frame_map[reward_name].last_frame_value
                    )
                    reward_struct.value = reward_struct.cur_frame_value - reward_struct.last_frame_value
            elif reward_name == "forward":
                reward_struct.value = self.m_main_calc_frame_map[reward_name].cur_frame_value
            elif reward_name == "last_hit":
                reward_struct.value = self.m_main_calc_frame_map[reward_name].cur_frame_value
            else:
                # Calculate zero-sum reward
                # 计算零和奖励
                reward_struct.cur_frame_value = (
                    self.m_main_calc_frame_map[reward_name].cur_frame_value
                    - self.m_enemy_calc_frame_map[reward_name].cur_frame_value
                )
                reward_struct.last_frame_value = (
                    self.m_main_calc_frame_map[reward_name].last_frame_value
                    - self.m_enemy_calc_frame_map[reward_name].last_frame_value
                )
                reward_struct.value = reward_struct.cur_frame_value - reward_struct.last_frame_value

            weight_sum += reward_struct.weight
            reward_sum += reward_struct.value * reward_struct.weight
            reward_dict[reward_name] = reward_struct.value
            
            # 技能奖励计算
            skill_rewards = self.calculate_skill_reward(
                frame_data,
                self.cached_main_hero,
                self.cached_enemy_hero
            )
    
            # 将技能奖励加入总奖励
            for skill_reward_name, skill_reward_value in skill_rewards.items():
                if skill_reward_name in self.m_cur_calc_frame_map:
                    weight = self.m_cur_calc_frame_map[skill_reward_name].weight
                else:
                    weight = GameConfig.REWARD_WEIGHT_DICT.get(skill_reward_name, 0.0)
                    self.m_cur_calc_frame_map[skill_reward_name] = RewardStruct(weight)
        
                reward_sum += skill_reward_value * weight
                reward_dict[skill_reward_name] = skill_reward_value
            # 血量管理奖励
            if self.cached_main_tower and self.cached_enemy_tower:
                hp_management_score = self.hp_manager.calculate_reward(
                    frame_data,
                    self.cached_main_hero,
                    self.cached_enemy_hero,
                    self.cached_main_tower,
                    self.cached_enemy_tower,
                    self.current_frame_no
                )
        
                # 获取权重
                if "hp_management" in self.m_cur_calc_frame_map:
                    weight = self.m_cur_calc_frame_map["hp_management"].weight
                else:
                    weight = GameConfig.REWARD_WEIGHT_DICT.get("hp_management", 0.0)
                    self.m_cur_calc_frame_map["hp_management"] = RewardStruct(weight)
        
                reward_sum += hp_management_score * weight
                reward_dict["hp_management"] = hp_management_score

            # 推塔推进安全奖励
            if self.cached_main_tower and self.cached_enemy_tower:
                safe_tower_rewards = self.safe_tower_manager.calculate_reward(
                    frame_data,
                    self.cached_main_hero,
                    self.cached_enemy_hero,
                    self.cached_enemy_tower,
                    self.current_frame_no
                )
        
                # 添加推塔部分
                tower_push_score = safe_tower_rewards["tower"]
                if "safe_tower_push" in self.m_cur_calc_frame_map:
                    weight = self.m_cur_calc_frame_map["safe_tower_push"].weight
                else:
                    weight = GameConfig.REWARD_WEIGHT_DICT.get("safe_tower_push", 0.0)
                    self.m_cur_calc_frame_map["safe_tower_push"] = RewardStruct(weight)
        
                reward_sum += tower_push_score * weight
                reward_dict["safe_tower_push"] = tower_push_score
        
                # 添加安全部分
                tower_safe_score = safe_tower_rewards["safe"]
                if "safe_tower_safe" in self.m_cur_calc_frame_map:
                    weight = self.m_cur_calc_frame_map["safe_tower_safe"].weight
                else:
                    weight = GameConfig.REWARD_WEIGHT_DICT.get("safe_tower_safe", 0.0)
                    self.m_cur_calc_frame_map["safe_tower_safe"] = RewardStruct(weight)
        
                reward_sum += tower_safe_score * weight
                reward_dict["safe_tower_safe"] = tower_safe_score

            # 守塔推塔平衡奖励
            if self.cached_main_tower and self.cached_enemy_tower:
                prt_tower_score = self.prt_tower_manager.calculate_reward(
                    frame_data,
                    self.cached_main_hero,
                    self.cached_enemy_hero,
                    self.cached_main_tower,
                    self.cached_enemy_tower,
                    self.current_frame_no
                )
        
                if "prt_tower" in self.m_cur_calc_frame_map:
                    weight = self.m_cur_calc_frame_map["prt_tower"].weight
                else:
                    weight = GameConfig.REWARD_WEIGHT_DICT.get("prt_tower", 0.0)
                    self.m_cur_calc_frame_map["prt_tower"] = RewardStruct(weight)
        
                reward_sum += prt_tower_score * weight
                reward_dict["prt_tower"] = prt_tower_score
                
        reward_dict["reward_sum"] = reward_sum
