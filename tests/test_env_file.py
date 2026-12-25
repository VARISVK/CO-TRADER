from env_file import validate_keys, write_env

KEY = "A" * 64


def test_rejects_values_that_would_inject_lines():
    for bad in (KEY + '"\nBASE_REST_URL=http://x', KEY + " x", KEY + "$HOME", "short", ""):
        assert validate_keys(bad, KEY)
        assert validate_keys(KEY, bad)
    assert validate_keys(KEY, KEY) is None


def test_write_env_keeps_other_lines(tmp_path):
    path = tmp_path / ".env"
    path.write_text("# note\nGEMINI_API_KEY=keep\nBINANCE_API_KEY=old", encoding="utf-8")
    write_env(str(path), {"BINANCE_API_KEY": "new", "BINANCE_API_SECRET": "s"})
    assert path.read_text(encoding="utf-8") == (
        '# note\nGEMINI_API_KEY=keep\nBINANCE_API_KEY="new"\nBINANCE_API_SECRET="s"\n'
    )
