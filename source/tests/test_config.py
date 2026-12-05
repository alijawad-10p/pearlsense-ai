"""Configuration and typed-error tests (SPEC §13.4, §17)."""

from __future__ import annotations

from pathlib import Path

import pytest

import config
from config import (
    ConfigError,
    ExtractionError,
    ImageError,
    ModelError,
    PearlSenseError,
    RedactionError,
    TemplateError,
    load_settings,
)

GOOD = {"MODEL_NAME": "some-model", "GEMINI_API_KEY": "real-looking-key"}


def test_valid_settings_use_defaults() -> None:
    s = load_settings(GOOD)
    assert s.model_provider == "google"
    assert s.model_name == "some-model"
    assert s.max_image_side == config.DEFAULT_MAX_IMAGE_SIDE
    assert s.stage == ""


def test_api_key_is_not_in_repr() -> None:
    assert "real-looking-key" not in repr(load_settings(GOOD))


@pytest.mark.parametrize("missing", ["MODEL_NAME", "GEMINI_API_KEY"])
def test_missing_required_names_the_variable(missing: str) -> None:
    env = {k: v for k, v in GOOD.items() if k != missing}
    with pytest.raises(ConfigError) as info:
        load_settings(env)
    assert info.value.variable == missing
    assert missing in str(info.value)


def test_placeholder_values_from_env_example_are_rejected() -> None:
    with pytest.raises(ConfigError, match="MODEL_NAME"):
        load_settings(
            {"MODEL_NAME": "<Gemini model ID pinned after evaluation>", **{"GEMINI_API_KEY": "k"}}
        )
    with pytest.raises(ConfigError, match="GEMINI_API_KEY"):
        load_settings({"MODEL_NAME": "m", "GEMINI_API_KEY": "your-api-key-here"})


def test_model_not_required_when_no_model_call() -> None:
    s = load_settings({}, require_model=False)
    assert s.model_name == ""


@pytest.mark.parametrize("value", ["abc", "100", "99999", "12.5"])
def test_invalid_max_image_side(value: str) -> None:
    with pytest.raises(ConfigError, match="MAX_IMAGE_SIDE"):
        load_settings({**GOOD, "MAX_IMAGE_SIDE": value})


def test_max_image_side_and_stage_are_read() -> None:
    s = load_settings({**GOOD, "MAX_IMAGE_SIDE": "2048", "PEARLSENSE_STAGE": "1b"})
    assert (s.max_image_side, s.stage) == (2048, "1b")


def test_unsupported_provider() -> None:
    with pytest.raises(ConfigError, match="MODEL_PROVIDER"):
        load_settings({**GOOD, "MODEL_PROVIDER": "other"})


def test_all_errors_share_a_base_class() -> None:
    for error in (ImageError, RedactionError, ModelError, ExtractionError, TemplateError):
        assert issubclass(error, PearlSenseError)
    assert issubclass(ConfigError, PearlSenseError)


def test_env_example_lists_exactly_the_variables_the_code_reads() -> None:
    example = Path(config.SOURCE_DIR / ".env.example").read_text(encoding="utf-8")
    names = [line.split("=", 1)[0] for line in example.splitlines() if "=" in line]
    assert tuple(names) == config.ENV_VARS


def test_env_example_holds_no_real_key() -> None:
    example = (config.SOURCE_DIR / ".env.example").read_text(encoding="utf-8")
    assert "GEMINI_API_KEY=your-api-key-here" in example


# ---- load_settings(env=None): the real environment and source/.env ------------------------


@pytest.fixture
def clean_environ(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """Remove every config variable, restoring the real environment after the test.

    Each name is set first so monkeypatch records it, because ``load_dotenv`` writes
    to ``os.environ`` directly and that must not leak into other tests.
    """
    for name in config.ENV_VARS:
        monkeypatch.setenv(name, "placeholder")
        monkeypatch.delenv(name)
    return monkeypatch


def test_env_none_reads_the_dotenv_file(clean_environ: pytest.MonkeyPatch, tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "MODEL_NAME=file-model\nGEMINI_API_KEY=file-key\nMAX_IMAGE_SIDE=2000\n", encoding="utf-8"
    )
    clean_environ.setattr(config, "ENV_FILE", env_file)
    settings = load_settings()
    assert (settings.model_name, settings.gemini_api_key, settings.max_image_side) == (
        "file-model",
        "file-key",
        2000,
    )


def test_real_environment_wins_over_the_dotenv_file(
    clean_environ: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("MODEL_NAME=file-model\nGEMINI_API_KEY=file-key\n", encoding="utf-8")
    clean_environ.setattr(config, "ENV_FILE", env_file)
    clean_environ.setenv("MODEL_NAME", "env-model")
    assert load_settings().model_name == "env-model"


def test_env_none_without_a_dotenv_file_names_the_missing_variable(
    clean_environ: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    clean_environ.setattr(config, "ENV_FILE", tmp_path / "missing.env")
    with pytest.raises(ConfigError) as info:
        load_settings()
    assert info.value.variable == "MODEL_NAME"
    assert load_settings(require_model=False).model_name == ""


def test_env_example_copied_unchanged_is_rejected(
    clean_environ: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    clean_environ.setattr(config, "ENV_FILE", config.SOURCE_DIR / ".env.example")
    with pytest.raises(ConfigError, match="MODEL_NAME"):
        load_settings()
