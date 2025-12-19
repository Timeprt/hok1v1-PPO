

import math
from agent_ppo.conf.conf import GameConfig


class HPManager:
    """血量管理奖励计算器"""
    
    def __init__(self, logger=None):
        self.logger = logger
        self.cfg = GameConfig.HP_MANAGEMENT_CONFIG
        
        # 泉水位置（出生点）
        self.fountain_pos = None
        self.fountain_pos_initialized = False
        
        # 血包位置（固定在塔下）
        self.blood_pack_pos = None
        self.blood_pack_pos_initialized = False
        
        # 血包状态追踪
        self.blood_pack_respawn_frame = 1800  # 第一个血包1800帧刷新
        self.blood_pack_available = False     # 血包是否可用
        self.last_blood_pack_eaten_frame = -9999  # 上次吃血包的帧号
        
        # 泉水回血追踪
        self.in_fountain = False              # 是否在泉水范围内
        self.fountain_enter_hp = 0            # 进入泉水时的血量
        self.fountain_rewarded = False        # 本次进入泉水是否已给奖励
        
        # 血包位置惩罚追踪
        self.near_empty_pack_warned = False   # 是否已警告过靠近空血包
    
    def reset(self):
        """重置状态（新对局开始时调用）"""
        self.fountain_pos = None
        self.fountain_pos_initialized = False
        self.blood_pack_pos = None
        self.blood_pack_pos_initialized = False
        
        self.blood_pack_respawn_frame = 1800
        self.blood_pack_available = False
        self.last_blood_pack_eaten_frame = -9999
        
        self.in_fountain = False
        self.fountain_enter_hp = 0
        self.fountain_rewarded = False
        self.near_empty_pack_warned = False
        
        if self.logger:
            self.logger.info("[HP Manager] Reset")
    
    def initialize_fountain_pos(self, hero):
        """初始化泉水位置（使用英雄的初始出生位置）"""
        if not self.fountain_pos_initialized:
            self.fountain_pos = (
                hero["actor_state"]["location"]["x"],
                hero["actor_state"]["location"]["z"]
            )
            self.fountain_pos_initialized = True
            
            if self.logger:
                self.logger.info(
                    f"[HP Manager] Fountain position initialized: "
                    f"({self.fountain_pos[0]:.0f}, {self.fountain_pos[1]:.0f})"
                )
    
    def initialize_blood_pack_pos(self, hero, main_tower):
        """初始化血包位置（在己方泉水与防御塔连线上的塔后位置）"""
        if not self.blood_pack_pos_initialized:
            if not self.fountain_pos_initialized:
                self.initialize_fountain_pos(hero)
            
            tower_pos = (
                main_tower["location"]["x"],
                main_tower["location"]["z"]
            )
            
            dx = tower_pos[0] - self.fountain_pos[0]
            dz = tower_pos[1] - self.fountain_pos[1]
            distance = math.sqrt(dx**2 + dz**2)
            
            if distance > 0:
                dx_norm = dx / distance
                dz_norm = dz / distance
                blood_pack_offset = -1000
                
                self.blood_pack_pos = (
                    tower_pos[0] + dx_norm * blood_pack_offset,
                    tower_pos[1] + dz_norm * blood_pack_offset
                )
            else:
                self.blood_pack_pos = tower_pos
            
            self.blood_pack_pos_initialized = True
            
            if self.logger:
                self.logger.info(
                    f"[HP Manager] Blood pack position initialized: "
                    f"({self.blood_pack_pos[0]:.0f}, {self.blood_pack_pos[1]:.0f})"
                )
    
    def is_near_position(self, hero_pos, target_pos, range_threshold):
        """判断是否在某个位置附近"""
        dist = math.dist(hero_pos, target_pos)
        return dist < range_threshold, dist
    
    def update_blood_pack_status(self, frame_no):
        """
        更新血包状态（是否可用）
        
        血包机制：
        - 第一个血包：1800帧（60秒）刷新
        - 后续血包：吃掉后2250帧（75秒）刷新
        """
        # 检查血包是否应该刷新
        if frame_no >= self.blood_pack_respawn_frame:
            self.blood_pack_available = True
    
    def check_blood_pack_eaten(self, main_hero, frame_no):
        """
        检查是否吃到血包
        
        判断依据：在血包100码范围内 + 血量增加
        
        Returns:
            bool: 是否吃到血包
        """
        if not self.blood_pack_available:
            return False
        
        hero_pos = (
            main_hero["actor_state"]["location"]["x"],
            main_hero["actor_state"]["location"]["z"]
        )
        
        # 判断是否在血包范围内
        near_pack, dist = self.is_near_position(hero_pos, self.blood_pack_pos, 1000)
        
        if near_pack:
            # 吃到血包
            self.blood_pack_available = False
            self.last_blood_pack_eaten_frame = frame_no
            self.blood_pack_respawn_frame = frame_no + 2250  # 下次刷新时间
            self.near_empty_pack_warned = False  # 重置警告
            return True
        
        return False
    
    def calculate_blood_pack_reward(self, main_hero, frame_no):
        """
        计算血包相关奖励
        
        场景1：血包存在时
            - 满血吃血包：-10
            - 70%-99%吃血包：+3
            - <70%吃血包：+10
        
        场景2：血包不存在时
            - 在血包位置100码范围内：-10（一次性）
        
        """
        hero_pos = (
            main_hero["actor_state"]["location"]["x"],
            main_hero["actor_state"]["location"]["z"]
        )
        
        main_hp_rate = main_hero["actor_state"]["hp"] / max(main_hero["actor_state"]["max_hp"], 1)
        
        score = 0.0
        reason = ""
        
        # 检查是否吃到血包
        ate_pack = self.check_blood_pack_eaten(main_hero, frame_no)
        
        if ate_pack:
            # 场景1：血包存在时，吃到了血包
            if main_hp_rate >= 0.99:
                score = -10.0
                reason = f"满血吃血包浪费(HP={main_hp_rate:.0%})"
            elif main_hp_rate >= 0.70:
                score = 3.0
                reason = f"血量较高吃血包(HP={main_hp_rate:.0%})"
            else:
                score = 10.0
                reason = f"低血量吃血包完美(HP={main_hp_rate:.0%})"
            
            if self.logger:
                self.logger.info(f"[HP-BloodPack] {reason}, Score={score:.1f}")
        
        else:
            # 场景2：血包不存在时
            if not self.blood_pack_available:
                near_pack, dist = self.is_near_position(hero_pos, self.blood_pack_pos, 1000)
                
                if near_pack and not self.near_empty_pack_warned:
                    # 在空血包位置附近，给予惩罚（一次性）
                    score = -20.0
                    reason = f"血包不存在却在血包位置(距离{dist:.0f})"
                    self.near_empty_pack_warned = True  # 标记已警告，避免重复
                    
                    if self.logger:
                        self.logger.info(f"[HP-BloodPack] {reason}, Score={score:.1f}")
                
                elif not near_pack:
                    # 离开血包区域，重置警告标志
                    self.near_empty_pack_warned = False
        
        return score
    
    def calculate_fountain_reward(self, main_hero, frame_no):
        """
        计算泉水回血奖励
        
        场景：血量<20%时回泉水
            - 到达泉水：+50（一次性）
            - 离开泉水：+(回血量/最大血量) × 50
        
        """
        hero_pos = (
            main_hero["actor_state"]["location"]["x"],
            main_hero["actor_state"]["location"]["z"]
        )
        
        main_hp = main_hero["actor_state"]["hp"]
        main_max_hp = main_hero["actor_state"]["max_hp"]
        main_hp_rate = main_hp / max(main_max_hp, 1)
        
        score = 0.0
        reason = ""
        
        # 判断是否在泉水范围内
        in_fountain_now, dist = self.is_near_position(hero_pos, self.fountain_pos, 1000)
        
        # 状态转换：进入泉水
        if in_fountain_now and not self.in_fountain:
            self.in_fountain = True
            self.fountain_enter_hp = main_hp
            self.fountain_rewarded = False
            
            # 只有血量<20%时才给奖励
            if main_hp_rate < 0.20:
                score = 40.0
                reason = f"残血回泉水正确(HP={main_hp_rate:.0%})"
                self.fountain_rewarded = True
                
                if self.logger:
                    self.logger.info(f"[HP-Fountain] {reason}, Score={score:.1f}")
        
        # 状态转换：离开泉水
        elif not in_fountain_now and self.in_fountain:
            self.in_fountain = False
            
            # 计算回血奖励（只要曾经给过进入奖励）
            if self.fountain_rewarded:
                hp_recovered = main_hp - self.fountain_enter_hp
                hp_recover_rate = hp_recovered / max(main_max_hp, 1)
                
                score = hp_recover_rate * 65.0
                reason = f"泉水回血(回复{hp_recover_rate:.0%}, {hp_recovered:.0f}/{main_max_hp:.0f})"
                
                if self.logger:
                    self.logger.info(f"[HP-Fountain] {reason}, Score={score:.1f}")
            
            self.fountain_rewarded = False
        
        return score
    
    def calculate_reward(self, frame_data, main_hero, enemy_hero, main_tower, enemy_tower, frame_no):
        """
        计算完整的血量管理奖励

        """
        # 初始化位置
        if not self.fountain_pos_initialized:
            self.initialize_fountain_pos(main_hero)
        
        if not self.blood_pack_pos_initialized:
            self.initialize_blood_pack_pos(main_hero, main_tower)
        
        # 更新血包状态
        self.update_blood_pack_status(frame_no)
        
        total_score = 0.0
        
        # 计算血包相关奖励
        blood_pack_score = self.calculate_blood_pack_reward(main_hero, frame_no)
        total_score += blood_pack_score
        
        # 计算泉水回血奖励
        fountain_score = self.calculate_fountain_reward(main_hero, frame_no)
        total_score += fountain_score
        
        return total_score