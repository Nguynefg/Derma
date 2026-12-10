"""Shared rules for new user/admin passwords; existing logins remain valid."""

PASSWORD_REQUIREMENT = "Mật khẩu phải có từ 6 đến 128 ký tự."


def valid_new_password(password: str) -> bool:
    return 6 <= len(password) <= 128
