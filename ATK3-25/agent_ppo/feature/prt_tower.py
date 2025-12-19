#!/usr/bin/env python3
# -*- coding: UTF-8 -*-


import math
from agent_ppo.conf.conf import GameConfig


class ProtectTowerManager:
    """保护/推塔平衡奖励计算器"""
    
    def __init__(self, logger=None):
        self.logger = logger
        self.cfg = GameConfig.PRT_TOWER_CONFIG
        
        # 记录上一帧的塔血量，用于计算掉血速度
        self.last_main_tower_hp = None
        self.last_enemy_tower_hp = None
        self.last_frame_no = -1

        self.fountain_pos = None
        self.fountain_initialized = False

        self.under_tower_state = {
        "is_under": False,           # 当前是否在塔下
        "last_exit_frame": -999999,  # 上次离开塔下的帧号
        "grace_period_frames": 60,   # 宽限期：60帧（2秒）
        }
        
        self.last_enemy_death_count = 0  # 上一帧敌方死亡次数
    
    def initialize_fountain_pos(self, main_hero):
        """
        初始化泉水位置（使用英雄的初始出生位置）
        只在第一次调用时执行
        """
        if not self.fountain_initialized:
            self.fountain_pos = (
                main_hero["actor_state"]["location"]["x"],
                main_hero["actor_state"]["location"]["z"]
            )
            self.fountain_initialized = True
            
    def is_hero_between_tower_and_fountain(self, hero_pos, tower_pos):
        """
        判断英雄是否在塔和泉水之间的矩形区域内

        """
        if not self.fountain_initialized:
            return False
        
        fountain_x, fountain_z = self.fountain_pos
        tower_x, tower_z = tower_pos
        hero_x, hero_z = hero_pos
        
        # 计算矩形边界（取塔和泉水坐标的最小/最大值）
        min_x = min(fountain_x, tower_x)
        max_x = max(fountain_x, tower_x)
        min_z = min(fountain_z, tower_z)
        max_z = max(fountain_z, tower_z)
        
        # 判断英雄是否在矩形内
        in_rect = (min_x <= hero_x <= max_x) and (min_z <= hero_z <= max_z)
        
        return in_rect

    def is_hero_under_tower_with_grace(self, hero_pos, tower_pos, current_frame):
        """
        判断英雄是否在塔下（带宽限期）

        """
        # 检查是否在矩形区域内
        in_rect = self.is_hero_between_tower_and_fountain(hero_pos, tower_pos)
        
        # 情况1：当前在塔下
        if in_rect:
            # 更新状态：在塔下
            self.under_tower_state["is_under"] = True
            # 重置离开时间（因为回到塔下了）
            self.under_tower_state["last_exit_frame"] = -999999
            return True
        
        # 情况2：当前不在塔下
        else:
            # 如果之前在塔下，记录离开时间
            if self.under_tower_state["is_under"]:
                self.under_tower_state["is_under"] = False
                self.under_tower_state["last_exit_frame"] = current_frame
            
            # 计算离开时间
            frames_since_exit = current_frame - self.under_tower_state["last_exit_frame"]
            grace_period = self.under_tower_state["grace_period_frames"]
            
            # 在宽限期内，仍算在塔下
            if frames_since_exit < grace_period:
                return True
            else:
                return False

    def reset(self):
        """重置状态（新对局开始时调用）"""
        self.last_main_tower_hp = None
        self.last_enemy_tower_hp = None
        self.last_frame_no = -1

        self.fountain_pos = None
        self.fountain_initialized = False

        self.under_tower_state = {
        "is_under": False,
        "last_exit_frame": -999999,
        "grace_period_frames": 60,
        }
        self.last_enemy_death_count = 0

    def calculate_distance(self, pos1, pos2):
        """计算两点之间的距离"""
        return math.dist(
            (pos1["x"], pos1["z"]),
            (pos2["x"], pos2["z"])
        )
    
    def get_tower_hp_loss_speed(self, main_tower, enemy_tower, frame_no):
        """
        计算双方防御塔的掉血速度
        
        """
        current_main_hp = main_tower["hp"]
        current_enemy_hp = enemy_tower["hp"]
        
        # 第一帧，记录初始值
        if self.last_main_tower_hp is None or self.last_frame_no < 0:
            self.last_main_tower_hp = current_main_hp
            self.last_enemy_tower_hp = current_enemy_hp
            self.last_frame_no = frame_no
            return 0.0, 0.0, False
        
        # 计算掉血量（正数表示掉血）
        main_tower_loss = self.last_main_tower_hp - current_main_hp
        enemy_tower_loss = self.last_enemy_tower_hp - current_enemy_hp
        
        # 更新记录
        self.last_main_tower_hp = current_main_hp
        self.last_enemy_tower_hp = current_enemy_hp
        self.last_frame_no = frame_no
        
        return main_tower_loss, enemy_tower_loss, True
    
    def get_enemy_hero_in_range(self, frame_data, main_hero):
        """
        检查敌方英雄是否在800码范围内
    
        """
        hero_pos = main_hero["actor_state"]["location"]
        main_camp = main_hero["actor_state"]["camp"]
        check_range = 8000  # 固定值
        
        hero_list = frame_data.get("hero_states", [])
        
        for hero in hero_list:
            if hero["actor_state"]["camp"] != main_camp:
                enemy_pos = hero["actor_state"]["location"]
                dist = self.calculate_distance(hero_pos, enemy_pos)
                
                if dist <= check_range:
                    return {
                        "in_range": True,
                        "enemy_hero": hero,
                        "distance": dist
                    }
        
        return {
            "in_range": False,
            "enemy_hero": None,
            "distance": float('inf')
        }
    
    def check_attack_target(self, main_hero, frame_data):
        """
        检查当前攻击目标类型
        
        """
        attack_target_id = main_hero["actor_state"].get("attack_target", 0)
        
        if attack_target_id == 0:
            return "none"
        
        main_camp = main_hero["actor_state"]["camp"]
        
        # 检查是否在攻击英雄
        hero_list = frame_data.get("hero_states", [])
        for hero in hero_list:
            if hero["actor_state"]["camp"] != main_camp:
                if hero["actor_state"]["hp"] > 0:
                    if hero["actor_state"]["runtime_id"] == attack_target_id:
                        return "hero"
        
        # 检查是否在攻击塔
        npc_list = frame_data.get("npc_states", [])
        for npc in npc_list:
            if npc.get("camp") != main_camp:
                if npc.get("sub_type") == "ACTOR_SUB_TOWER":
                    if npc.get("runtime_id") == attack_target_id:
                        return "tower"
        
        return "other"
    
    def calculate_reward(self, frame_data, main_hero, enemy_hero, main_tower, enemy_tower, frame_no):
        """
        计算保护/推塔平衡奖励
        
        策略：
        1. 我方塔掉血速度 > 敌方：保护己方塔（打英雄+1.0，其他-0.8）
        2. 我方塔掉血速度 < 敌方：继续推塔（打塔+1.0，打英雄+0.5，其他-0.8）

        """
        if not self.fountain_initialized:
            self.initialize_fountain_pos(main_hero)

        current_enemy_death_count = enemy_hero["deadCnt"]
        did_kill_enemy = current_enemy_death_count > self.last_enemy_death_count
        self.last_enemy_death_count = current_enemy_death_count

        # 计算双方塔的掉血速度
        main_loss, enemy_loss, is_valid = self.get_tower_hp_loss_speed(
            main_tower, enemy_tower, frame_no
        )
        
        # 第一帧，无奖励
        if not is_valid:
            return 0.0
        
        # 只有当我方塔在掉血时才进行检查
        if main_loss <= 0:
            return 0.0
        
        score = 0.0
        reason = ""
        
        # 检查敌方英雄是否在范围内
        enemy_info = self.get_enemy_hero_in_range(frame_data, main_hero)
        in_range = enemy_info["in_range"]
        distance = enemy_info["distance"]
        
        # 检查当前攻击目标
        attack_target = self.check_attack_target(main_hero, frame_data)
        
        # ========== 情况1：我方塔掉血速度 > 敌方（我方塔更危险） ==========
        if main_loss > enemy_loss:
            # 策略：保护己方塔，优先打英雄
            if in_range and attack_target == "hero":
                score = 1.0
                reason = f"正确保护塔-打英雄(我塔-{main_loss:.0f}, 敌塔-{enemy_loss:.0f}, 距{distance:.0f})"

                if did_kill_enemy:
                    score *= 1.5 # 击杀进一步奖励
            else:
                # 其他情况都是错误的
                score = -0.8
                if not in_range:
                    reason = f"应保护塔但敌人不在范围(我塔-{main_loss:.0f}, 敌塔-{enemy_loss:.0f})"
                elif attack_target == "tower":
                    reason = f"应保护塔却在推塔(我塔-{main_loss:.0f}, 敌塔-{enemy_loss:.0f})"
                elif attack_target == "other":
                    reason = f"应保护塔但打其他目标(我塔-{main_loss:.0f}, 敌塔-{enemy_loss:.0f})"
                else:  # none
                    reason = f"应保护塔但无攻击(我塔-{main_loss:.0f}, 敌塔-{enemy_loss:.0f})"

            main_hero_pos = (
                main_hero["actor_state"]["location"]["x"],
                main_hero["actor_state"]["location"]["z"]
            )
            main_tower_pos = (
                main_tower["location"]["x"],
                main_tower["location"]["z"]
            )
            
            # # 检查我方英雄是否在塔下
            # is_under_tower = self.is_hero_between_tower_and_fountain(
            #     main_hero_pos, main_tower_pos
            # )
            
            is_under_tower = self.is_hero_under_tower_with_grace(
                main_hero_pos, main_tower_pos, frame_no
            )


            # 检查敌方英雄是否威胁我方塔
            enemy_hero_pos = (
                enemy_hero["actor_state"]["location"]["x"],
                enemy_hero["actor_state"]["location"]["z"]
            )
            enemy_to_tower_dist = self.calculate_distance(
                {"x": enemy_hero_pos[0], "z": enemy_hero_pos[1]},
                main_tower["location"]
            )
            
            is_enemy_threatening = enemy_to_tower_dist <= 8500  
            
            # 如果满足条件，奖励翻倍
            if is_under_tower and is_enemy_threatening and attack_target == "hero":
                score *= 3.2

                # debug
                frames_since_exit = frame_no - self.under_tower_state["last_exit_frame"]
                if frames_since_exit < self.under_tower_state["grace_period_frames"]:
                    # 在宽限期内
                    if self.logger:
                        self.logger.debug(
                            f"[PrtTower-Grace] 宽限期防守! "
                            f"离开塔{frames_since_exit}帧, "
                            f"距塔{enemy_to_tower_dist:.0f}, "
                            f"Score: {score:.1f}"
                        )

        
        # ========== 情况2：我方塔掉血速度 < 敌方（敌方塔更危险） ==========
        elif main_loss < enemy_loss:
            # 策略：继续推塔，打塔最好，打英雄也可以
            if attack_target == "tower":
                score = 1.0
                reason = f"正确推塔-打塔(我塔-{main_loss:.0f}, 敌塔-{enemy_loss:.0f})"
            elif in_range and attack_target == "hero":
                score = 0.5
                reason = f"推塔时打英雄可接受(我塔-{main_loss:.0f}, 敌塔-{enemy_loss:.0f}, 距{distance:.0f})"
            else:
                # 其他情况都是错误的
                score = -0.8
                if not in_range and attack_target == "hero":
                    reason = f"应推塔但英雄不在范围(我塔-{main_loss:.0f}, 敌塔-{enemy_loss:.0f})"
                elif attack_target == "other":
                    reason = f"应推塔但打其他目标(我塔-{main_loss:.0f}, 敌塔-{enemy_loss:.0f})"
                else:  # none
                    reason = f"应推塔但无攻击(我塔-{main_loss:.0f}, 敌塔-{enemy_loss:.0f})"
        
        # ========== 情况3：双方塔掉血速度相等 ==========
        else:
            # 均势，打英雄或打塔都可以，但不能什么都不做
            if attack_target == "hero" and in_range:
                score = 0.5
                reason = f"均势-打英雄(我塔-{main_loss:.0f}, 敌塔-{enemy_loss:.0f})"
            elif attack_target == "tower":
                score = 0.5
                reason = f"均势-推塔(我塔-{main_loss:.0f}, 敌塔-{enemy_loss:.0f})"
            else:
                score = -0.5
                reason = f"均势但行动不明确(我塔-{main_loss:.0f}, 敌塔-{enemy_loss:.0f})"
        
        
        return score