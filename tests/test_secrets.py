from structurebreak_api.secrets import decrypt_secret, encrypt_secret, mask_secret


def test_encrypt_decrypt_roundtrip() -> None:
    value = "binance-api-secret-123456"
    token = encrypt_secret(value)
    assert token != value
    assert value not in token
    assert decrypt_secret(token) == value


def test_mask_secret() -> None:
    assert mask_secret("abcdef123456") == "••••3456"
    assert mask_secret("short") == "••••"
