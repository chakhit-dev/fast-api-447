import time
import uuid

user_states = {}

STATE_TTL_SECONDS = 1800


def create_user_state(
    user_id: str,
    source: str,
    step: str,
    data: dict
):
    user_states[user_id] = {
        "state_id": uuid.uuid4().hex[:12],
        "source": source,
        "step": step,
        "expires_at": time.time() + STATE_TTL_SECONDS,
        "data": data,
    }

    return user_states[user_id]


def get_user_state(user_id: str):
    state = user_states.get(user_id)

    if not state:
        return None

    if time.time() > state["expires_at"]:
        user_states.pop(user_id, None)
        return None

    return state


def clear_user_state(user_id: str, state_id: str = None):
    state = user_states.get(user_id)

    if not state:
        return False

    if state_id and state.get("state_id") != state_id:
        return False

    user_states.pop(user_id, None)
    return True

def update_user_state(
    user_id: str,
    updates: dict,
    state_id: str = None,
    step: str = None
):
    state = get_user_state(user_id)

    if not state:
        return None

    # ตรวจสอบว่าเป็น State เดิม
    if state_id and state["state_id"] != state_id:
        return None

    # อัปเดตข้อมูลใน data
    if updates:
        state["data"].update(updates)

    # เปลี่ยนขั้นตอน
    if step:
        state["step"] = step

    # ต่ออายุ State
    state["expires_at"] = time.time() + STATE_TTL_SECONDS

    return state