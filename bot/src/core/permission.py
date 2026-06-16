"""
权限系统 —— 角色/用户/访问控制/频率限制
配置: config/access.json
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

# ============================================================
# 配置加载
# ============================================================
CONFIG_PATH = Path(os.getenv("ACCESS_CONFIG", "config/access.json"))

_roles: dict = {}
_users: dict = {}
_permissions: dict = {}
_reply_templates: dict = {}

# 每日使用计数 { "user_id": { "feature": "2025-06-15", "feature": count } }
_daily_usage: dict[str, dict[str, int]] = {}
_today: str = datetime.now().strftime("%Y%m%d")


def load_config():
    """加载/重载配置文件"""
    global _roles, _users, _permissions, _reply_templates
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            config = json.load(f)
        _roles = config.get("roles", {})
        _users = config.get("users", {})
        _permissions = config.get("permissions", {})
        _reply_templates = config.get("reply_templates", {})
        return True
    except Exception as e:
        print(f"[Permission] 配置加载失败: {e}")
        return False


# 启动时加载
load_config()


# ============================================================
# 角色查询
# ============================================================
def get_user_role(user_id: str) -> str:
    """获取用户角色，未配置则返回 'user'"""
    uid = str(user_id)
    return _users.get(uid, "user")


def get_role_level(role: str) -> int:
    """获取角色等级数值"""
    return _roles.get(role, {}).get("level", 10)


def set_user_role(user_id: str, role: str, persist: bool = True):
    """设置用户角色（内存+可选持久化）"""
    _users[str(user_id)] = role
    if persist:
        _save_users()


def _save_users():
    """保存用户角色到配置文件"""
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            config = json.load(f)
        config["users"] = _users
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[Permission] 写入配置失败: {e}")


# ============================================================
# 权限检查
# ============================================================
def can_use(user_id: str, feature: str) -> tuple[bool, str]:
    """
    检查用户能否使用某功能
    返回: (允许?, 拒绝原因)
    """
    uid = str(user_id)
    role = get_user_role(uid)

    # blocked 直接拒绝
    if role == "blocked":
        return False, _reply_templates.get("blocked", "权限不足")

    # 功能权限检查
    perm = _permissions.get(feature)
    if perm is None:
        return True, ""  # 未定义的功能默认允许

    required_level = perm.get("level", 1)
    user_level = get_role_level(role)
    if user_level < required_level:
        return False, _reply_templates.get("no_permission", "权限不足")

    # 频率限制检查
    daily_limit = perm.get("daily_limit", 0)
    if daily_limit > 0:
        global _today
        today = datetime.now().strftime("%Y%m%d")
        if today != _today:
            _daily_usage.clear()
            _today = today

        usage = _daily_usage.get(uid, {}).get(feature, 0)
        if usage >= daily_limit:
            return False, _reply_templates.get("rate_limit", "今日已达上限")

    return True, ""


def record_usage(user_id: str, feature: str):
    """记录功能使用次数"""
    uid = str(user_id)
    if uid not in _daily_usage:
        _daily_usage[uid] = {}
    _daily_usage[uid][feature] = _daily_usage[uid].get(feature, 0) + 1


# ============================================================
# 管理员命令辅助
# ============================================================
def is_admin(user_id: str) -> bool:
    """是否是管理员及以上"""
    return get_role_level(get_user_role(str(user_id))) >= 80


def list_users() -> dict:
    """列出所有已配置用户"""
    return dict(_users)


def get_permissions_info() -> dict:
    """获取权限配置信息"""
    return dict(_permissions)
