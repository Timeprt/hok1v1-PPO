#!/usr/bin/env python3
# -*- coding: UTF-8 -*-


import math
import json
from agent_ppo.conf.conf import GameConfig


class HPManager:
    """血量管理奖励计算器"""
    
    def __init__(self, logger=None):
        self.logger = logger
        self.cfg = GameConfig.HP_MANAGEMENT_CONFIG
        self.fountain_pos = None
        self.fountain_pos_initialized = False

        # 血包位置
        self.blood_pack_pos = None
        self.blood_pack_pos_initialized = False

    def initialize_fountain_pos(self, hero):
        """
        初始化泉水位置（使用英雄的初始出生位置）
        """
        if not self.fountain_pos_initialized:
            self.fountain_pos = (
                hero["actor_state"]["location"]["x"],
                hero["actor_state"]["location"]["z"]
            )
            self.fountain_pos_initialized = True
        
    def initialize_blood_pack_pos(self, hero, main_tower):
        """
        初始化血包位置（设定为：在己方泉水与防御塔连线上的塔下位置）
        """
        if not self.blood_pack_pos_initialized:
            # 确保泉水位置已初始化
            if not self.fountain_pos_initialized:
                self.initialize_fountain_pos(hero)
        
            # 获取塔的位置
            tower_pos = (
                main_tower["location"]["x"],
                main_tower["location"]["z"]
            )
        
            # 计算泉水到塔的方向向量
            dx = tower_pos[0] - self.fountain_pos[0]
            dz = tower_pos[1] - self.fountain_pos[1]
        
            # 计算距离
            distance = math.sqrt(dx**2 + dz**2)
        
            if distance > 0:
                # 单位方向向量
                dx_norm = dx / distance
                dz_norm = dz / distance
            
                # 血包位置：从泉水向塔方向，在塔下附近（塔前方200单位）
                # 可以调整这个距离来改变血包的具体位置
                blood_pack_offset = -200  # 负数表示在塔后方（更靠近泉水）
            
                self.blood_pack_pos = (
                    tower_pos[0] + dx_norm * blood_pack_offset,
                    tower_pos[1] + dz_norm * blood_pack_offset
                )
            else:
                # 如果泉水和塔重合（异常情况），血包就在塔的位置
                self.blood_pack_pos = tower_pos
        
            self.blood_pack_pos_initialized = True
        
    
    def get_position_type(self, hero, main_tower, enemy_tower, fountain_pos=None):

        if not self.fountain_pos_initialized:
            self.initialize_fountain_pos(hero)
        
        hero_pos = (
            hero["actor_state"]["location"]["x"],
            hero["actor_state"]["location"]["z"],
        )
        
        main_tower_pos = (main_tower["location"]["x"], main_tower["location"]["z"])
        enemy_tower_pos = (enemy_tower["location"]["x"], enemy_tower["location"]["z"])
        
        dist_to_fountain = math.dist(hero_pos, self.fountain_pos)
        dist_to_main_tower = math.dist(hero_pos, main_tower_pos)
        dist_to_enemy_tower = math.dist(hero_pos, enemy_tower_pos)
        dist_to_cake = math.dist(hero_pos, self.blood_pack_pos)
        
        # 判断位置
        if dist_to_fountain < self.cfg["fountain_distance"]:
            return "fountain"
        elif dist_to_main_tower < self.cfg["tower_safe_distance"]:
            return "near_tower"
        elif dist_to_enemy_tower < dist_to_main_tower:
            return "enemy_area"
        elif dist_to_cake < self.cfg["blood_pack_distance"]:
            return "cake_area"
        else:
            return "mid_field"
    
    def count_nearby_minions(self, frame_data, position, radius, camp):
        
        count = 0
        npc_list = frame_data.get("npc_states", [])
        
        for npc in npc_list:
            if npc.get("sub_type") == "ACTOR_SUB_SOLDIER" and npc.get("camp") == camp:
                npc_pos = (npc["location"]["x"], npc["location"]["z"])
                if math.dist(position, npc_pos) < radius:
                    count += 1
        
        return count
    
    def check_blood_pack_nearby(self, frame_data, hero_pos, main_tower):
        
        # 确保血包位置已初始化
        if not self.blood_pack_pos_initialized:
        # 需要hero数据来初始化，这里通过cached_main_hero获取
        # 在calculate_reward中会先调用initialize_blood_pack_pos
            return False, 0
    
        # 计算英雄到血包的距离
        dist = math.dist(hero_pos, self.blood_pack_pos)
    
        # 判断是否在血包拾取范围内
        has_pack = dist < self.cfg["blood_pack_distance"]
    
        return has_pack, dist
    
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
    
    def calculate_reward(self, frame_data, main_hero, enemy_hero, main_tower, enemy_tower, frame_no):
        """
        计算血量管理奖励
        
        策略：
        1. 极度残血(30%) -> 优先点恢复 > 塔下血包 > 回泉水
        2. 低血量(50%) + 对拼劣势(敌方血量高50%) -> 优先回血
        3. 击杀后低血量 -> 根据战术决定是否回城
        4. 反杀机会判断
        """
        # 自动初始化泉水位置（只在第一次调用时执行）
        if not self.fountain_pos_initialized:
            self.initialize_fountain_pos(main_hero)

        # 自动初始化血包位置
        if not self.blood_pack_pos_initialized:
            self.initialize_blood_pack_pos(main_hero, main_tower)
    

        # 获取血量信息
        main_hp_rate = main_hero["actor_state"]["hp"] / max(main_hero["actor_state"]["max_hp"], 1)
        enemy_hp_rate = enemy_hero["actor_state"]["hp"] / max(enemy_hero["actor_state"]["max_hp"], 1)
        hp_advantage = main_hp_rate - enemy_hp_rate
        
        # 获取位置信息
        hero_pos = (
            main_hero["actor_state"]["location"]["x"],
            main_hero["actor_state"]["location"]["z"]
        )
        position_type = self.get_position_type(main_hero, main_tower, enemy_tower)
        
        # 计算与敌人距离
        distance_to_enemy = self.calculate_distance_between_heroes(main_hero, enemy_hero)
        
        # 检查血包
        has_blood_pack, pack_distance = self.check_blood_pack_nearby(frame_data, hero_pos, main_tower)
        
        # 检查击杀状态
        enemy_just_died = enemy_hero["actor_state"]["hp"] <= 0
        
        score = 0.0
        decision_reason = ""
        
        # ========== 场景1：极度危险（血量<30%） ==========
        if main_hp_rate < self.cfg["critical_hp"]:
            # 检查是否有反杀机会
            can_counter_kill = (
                enemy_hp_rate < self.cfg["can_kill_hp_threshold"] and 
                distance_to_enemy < 1000
            )
            
            if can_counter_kill:
                # 反杀机会：如果在进攻位置，给予奖励
                if position_type in ["mid_field", "enemy_area"]:
                    score += 1.0
                    decision_reason = "极残但有反杀机会，保持压制"
                else:
                    score -= 1.0
                    decision_reason = "有反杀机会但位置不佳"
            else:
                # 无反杀机会，必须撤退回血
                if position_type == "fountain":
                    score += 1.5
                    decision_reason = "极残回泉水正确"
                elif position_type == "near_tower" and has_blood_pack:
                    score += 0.5
                    decision_reason = "塔下捡血包正确"
                elif position_type == "near_tower":
                    score -= 0.5
                    decision_reason = "塔下等待血包/回血，太残了不适用，要回城"
                else:
                    # 极残还在外面，严厉惩罚
                    score -= 1.0
                    decision_reason = "极残还在野外，极度危险"
        
        # ========== 场景2：低血量对拼（血量<50%且血量劣势） ==========
        elif main_hp_rate < self.cfg["low_hp"] and hp_advantage < -self.cfg["hp_disadvantage"]:
            # 血量劣势明显，应该撤退
            if position_type == "fountain":
                score += 1.2
                decision_reason = "劣势回泉水正确"
            elif position_type == "near_tower" and has_blood_pack:
                score += 0.1
                decision_reason = "劣势退守塔下血包正确"
            elif distance_to_enemy > 1000:
                score += 0.1
                decision_reason = "劣势保持距离正确"
            else:
                # 劣势还在靠近敌人
                score -= 0.2
                decision_reason = "血量劣势还在对拼，危险"
        
        # ========== 场景3：击杀后的决策（血量<50%） ==========
        elif main_hp_rate < self.cfg["low_hp"]:
            if enemy_just_died or enemy_hp_rate == 0:
                # 击杀后的战术判断
                enemy_tower_pos = (enemy_tower["location"]["x"], enemy_tower["location"]["z"])
                
                # 统计己方小兵
                ally_minion_count = self.count_nearby_minions(
                    frame_data, enemy_tower_pos, 1500, main_hero["actor_state"]["camp"]
                )
                
                # 检查能否推塔
                can_push_tower = ally_minion_count >= self.cfg["minion_push_count"]
                
                # 敌方塔血量
                enemy_tower_hp_rate = enemy_tower["hp"] / max(enemy_tower["max_hp"], 1)
                tower_low = enemy_tower_hp_rate < 1.1
                
                if can_push_tower or tower_low:
                    # 有推塔机会，继续战斗
                    if position_type == "enemy_area":
                        score += 1.2
                        decision_reason = f"击杀后有推塔机会(兵{ally_minion_count}个)，继续推进"
                    else:
                        score -= 0.5
                        decision_reason = "击杀后应推塔但位置不对"
                else:
                    # 无推塔机会，应该回城
                    if position_type == "fountain":
                        score += 1.0
                        decision_reason = "击杀后无推塔机会，回城正确"
                    elif position_type == "near_tower" and has_blood_pack:
                        score += 0.1
                        decision_reason = "击杀后塔下回血正确"
                    else:
                        score -= 0.8
                        decision_reason = "击杀后应回城但在游荡"
            else:
                # 非击杀后的低血量，正常回血判断
                if position_type == "fountain" or (position_type == "near_tower" and has_blood_pack):
                    score += 0.5
                    decision_reason = "低血量回血正确"
                elif distance_to_enemy < 400:
                    score -= 0.5
                    decision_reason = "低血量还在危险距离"
        
        # ========== 场景4：血量健康时的判断 ==========
        else:
            # 血量健康（>50%）
            if position_type == "fountain":
                # 血量健康还在泉水，浪费时间
                score -= 1.0
                decision_reason = "血量健康不应待在泉水"
            elif position_type == "enemy_area":
                # 血量健康在敌方区域，正确压制
                score += 1.0
                decision_reason = "血量健康主动压制"
            else:
                # 正常状态，鼓励打架
                score -= 0.8
                decision_reason = "血量健康正常游戏"
        
        
        return score