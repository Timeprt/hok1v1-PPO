#!/usr/bin/env python3
# -*- coding: UTF-8 -*-

import math
from agent_ppo.conf.conf import GameConfig


class SafeTowerManager:
    """安全推塔奖励计算器"""
    
    def __init__(self, logger=None):
        self.logger = logger
        self.cfg = GameConfig.SAFE_TOWER_CONFIG
        
        # 记录上一帧的数据，用于计算变化量
        self.last_main_hero_hp = None
        self.last_enemy_tower_hp = None
        self.last_frame_no = -1
    
    def reset(self):
        """重置状态（新对局开始时调用）"""
        self.last_main_hero_hp = None
        self.last_enemy_tower_hp = None
        self.last_frame_no = -1
        
        if self.logger:
            self.logger.info("[Safe Tower] Reset state")
    
    def calculate_distance(self, pos1, pos2):
        """计算两点之间的距离"""
        return math.dist(
            (pos1["x"], pos1["z"]),
            (pos2["x"], pos2["z"])
        )
    
    def get_nearby_enemies(self, frame_data, main_hero, attack_range):
        """
        获取攻击范围内的敌方单位
    
        """
        hero_pos = main_hero["actor_state"]["location"]
        main_camp = main_hero["actor_state"]["camp"]
        
        nearby = {
            "heroes": [],
            "towers": [],
            "minions": []
        }
        
        # 检查敌方英雄
        hero_list = frame_data.get("hero_states", [])
        for hero in hero_list:
            if hero["actor_state"]["camp"] != main_camp:
                enemy_pos = hero["actor_state"]["location"]
                dist = self.calculate_distance(hero_pos, enemy_pos)
                if dist <= attack_range:
                    nearby["heroes"].append({
                        "type": "hero",
                        "distance": dist,
                        "hp": hero["actor_state"]["hp"],
                        "data": hero
                    })
        
        # 检查敌方建筑和小兵
        npc_list = frame_data.get("npc_states", [])
        for npc in npc_list:
            if npc.get("camp") != main_camp:
                npc_pos = npc.get("location")
                if npc_pos:
                    dist = self.calculate_distance(hero_pos, npc_pos)
                    if dist <= attack_range:
                        sub_type = npc.get("sub_type", "")
                        
                        if sub_type == "ACTOR_SUB_TOWER":
                            nearby["towers"].append({
                                "type": "tower",
                                "distance": dist,
                                "hp": npc.get("hp", 0),
                                "data": npc
                            })
                        elif sub_type == "ACTOR_SUB_SOLDIER":
                            nearby["minions"].append({
                                "type": "minion",
                                "distance": dist,
                                "hp": npc.get("hp", 0),
                                "data": npc
                            })
        
        return nearby
    
    def calculate_tower_push_reward(self, main_hero, enemy_tower, frame_no):
        """
        计算推塔奖励部分
        
        策略：自身血量降低值 < 敌方防御塔降低值
        （允许短暂扛塔，但不鼓励持续扛塔）

        """
        current_hero_hp = main_hero["actor_state"]["hp"]
        current_tower_hp = enemy_tower["hp"]
        
        # 第一帧，记录初始值
        if self.last_main_hero_hp is None or self.last_frame_no < 0:
            self.last_main_hero_hp = current_hero_hp
            self.last_enemy_tower_hp = current_tower_hp
            self.last_frame_no = frame_no
            return 0.0, "Null"
        
        # 计算血量变化（降低值为正数）
        hero_hp_loss = self.last_main_hero_hp - current_hero_hp
        tower_hp_loss = self.last_enemy_tower_hp - current_tower_hp
        
        # 更新记录
        self.last_main_hero_hp = current_hero_hp
        self.last_enemy_tower_hp = current_tower_hp
        self.last_frame_no = frame_no
        
        score = 0.0
        reason = ""
        
        # 情况1：塔血量降低了（在推塔）
        if tower_hp_loss > 0:
            # 子情况1a：没有掉血，完美推塔
            if hero_hp_loss <= 0:
                score = 1.0
                reason = f"完美推塔(塔-{tower_hp_loss:.0f}, 自身0)"
            
            # 子情况1b：掉血少于塔的伤害（交换有利）
            elif hero_hp_loss < tower_hp_loss:
                # 根据交换比例给分
                ratio = tower_hp_loss / max(hero_hp_loss, 1)
                score = -0.3 + 0.3 * min(ratio / 2.0, 1.0)  # -0.3-0分
                reason = f"有利推塔(塔-{tower_hp_loss:.0f}, 自身-{hero_hp_loss:.0f}, 比例{ratio:.1f})"
            
            # 子情况1c：掉血等于或略多于塔的伤害（不接受）
            elif hero_hp_loss < tower_hp_loss * self.cfg["acceptable_hp_loss_ratio"]:
                score = -0.5
                reason = f"推塔(塔-{tower_hp_loss:.0f}, 自身-{hero_hp_loss:.0f})"
            
            # 子情况1d：掉血远多于塔的伤害（不划算）
            else:
                score = -1.0
                reason = f"亏损推塔(塔-{tower_hp_loss:.0f}, 自身-{hero_hp_loss:.0f})"
        
        # 情况2：塔血量没变，但自己在掉血（可能在扛塔但没打塔）
        elif tower_hp_loss == 0 and hero_hp_loss > 0:
            score = -1.5
            reason = f"扛塔无效(塔0, 自身-{hero_hp_loss:.0f})"
        
        # 情况3：都没变化（正常，无奖励）
        else:
            score = 0.0
            reason = "无推塔行为"
        
        return score, reason
    
    def calculate_safe_push_reward(self, frame_data, main_hero):
        """
        计算安全推塔奖励部分     
        策略：攻击范围内有敌人、塔/小兵时，优先打敌人
        """
        attack_range = self.cfg["check_range"]
        
        # 获取攻击范围内的敌方单位
        nearby = self.get_nearby_enemies(frame_data, main_hero, attack_range)
        
        has_enemy_heroes = len(nearby["heroes"]) > 0
        has_towers = len(nearby["towers"]) > 0
        has_minions = len(nearby["minions"]) > 0
        
        score = 0.0
        reason = ""
        
        # 情况1：范围内同时有敌方英雄和塔/小兵
        if has_enemy_heroes and (has_towers or has_minions):
            # 检查当前攻击目标（通过attack_target判断）
            attack_target_id = main_hero["actor_state"].get("attack_target", 0)
            
            # 判断是否在攻击英雄
            is_attacking_hero = False
            for hero_info in nearby["heroes"]:
                hero_runtime_id = hero_info["data"]["actor_state"]["runtime_id"]
                if attack_target_id == hero_runtime_id:
                    is_attacking_hero = True
                    break
            
            if is_attacking_hero:
                score = 1.0
                reason = f"正确优先打英雄(英雄{len(nearby['heroes'])}, 塔{len(nearby['towers'])}, 兵{len(nearby['minions'])})"
            else:
                # 检查是否在打塔或小兵
                is_attacking_structure = False
                
                # 检查是否在打塔
                for tower_info in nearby["towers"]:
                    tower_runtime_id = tower_info["data"].get("runtime_id", 0)
                    if attack_target_id == tower_runtime_id:
                        is_attacking_structure = True
                        break
                
                # 检查是否在打小兵
                if not is_attacking_structure:
                    for minion_info in nearby["minions"]:
                        minion_runtime_id = minion_info["data"].get("runtime_id", 0)
                        if attack_target_id == minion_runtime_id:
                            is_attacking_structure = True
                            break
                
                if is_attacking_structure:
                    score = -0.5
                    reason = f"应打英雄却打塔/兵(英雄{len(nearby['heroes'])}, 塔{len(nearby['towers'])}, 兵{len(nearby['minions'])})"
                else:
                    score = -0.8
                    reason = "未明确攻击目标"
        
        # 情况2-1：只有塔/小兵，没有敌方英雄（
        elif not has_enemy_heroes and has_minions:
            attack_target_id = main_hero["actor_state"].get("attack_target", 0)
            

            # 判断是否在打小兵
            is_attacking_minion = False
            for minion_info in nearby["minions"]:
                minion_runtime_id = minion_info["data"].get("runtime_id", 0)
                if attack_target_id == minion_runtime_id:
                    is_attacking_minion = True
                    break
                
            if is_attacking_minion:
                score = 1.0
                reason = f"正确清兵(兵{len(nearby['minions'])}, 塔{len(nearby['towers'])})"
            else:
                # 检查是否在打塔
                is_attacking_tower = False
                for tower_info in nearby["towers"]:
                    tower_runtime_id = tower_info["data"].get("runtime_id", 0)
                    if attack_target_id == tower_runtime_id:
                        is_attacking_tower = True
                        break
                    
                if is_attacking_tower:
                    score = -0.2
                    reason = f"有兵不清却打塔(兵{len(nearby['minions'])}, 塔{len(nearby['towers'])})"
                else:
                    score = -0.7
                    reason = f"有兵不清且无目标(兵{len(nearby['minions'])})"

        # 情况2-2：只有塔，没有其他
        elif not has_enemy_heroes and has_towers and not has_minions:
            attack_target_id = main_hero["actor_state"].get("attack_target", 0)
            
            # 判断是否在打塔
            is_attacking_tower = False
            for tower_info in nearby["towers"]:
                tower_runtime_id = tower_info["data"].get("runtime_id", 0)
                if attack_target_id == tower_runtime_id:
                    is_attacking_tower = True
                    break
            
            if is_attacking_tower:
                # 提高推塔奖励，鼓励快速拔塔
                score = 1.2
                reason = f"无兵线全力推塔(塔{len(nearby['towers'])})"
            else:
                score = -0.5
                reason = "无兵线应推塔但未攻击"

        
        # 情况3：只有敌方英雄
        elif has_enemy_heroes and not has_towers and not has_minions:
            score = 0.2
            reason = f"对拼场景(英雄{len(nearby['heroes'])})"
        
        # 情况4：范围内什么都没有
        else:
            score = -0.2
            reason = "范围内无敌方单位"
        
        return score, reason
    
    def calculate_reward(self, frame_data, main_hero, enemy_hero, enemy_tower, frame_no):
        """
        计算完整的安全推塔奖励
        
        Args:
            frame_data: 帧数据
            main_hero: 己方英雄
            enemy_hero: 敌方英雄
            enemy_tower: 敌方防御塔
            frame_no: 当前帧号
            
        Returns:
            dict: {"tower": score, "safe": score}
        """
        rewards = {
            "tower": 0.0,
            "safe": 0.0
        }
        
        # 计算推塔奖励
        tower_score, tower_reason = self.calculate_tower_push_reward(
            main_hero, enemy_tower, frame_no
        )
        rewards["tower"] = tower_score
        
        # 计算安全推塔奖励
        safe_score, safe_reason = self.calculate_safe_push_reward(
            frame_data, main_hero
        )
        rewards["safe"] = safe_score
        
        
        return rewards