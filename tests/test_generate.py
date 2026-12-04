import datetime as dt
import enum
import typing as t
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import AliasChoices, AliasPath, BaseModel

from goodconf import Field, GoodConf, GoodConfConfigDict


class Color(enum.Enum):
    RED = "red"


def test_generate_json() -> None:
    class AppConfig(GoodConf):
        """Configuration for My App"""

        debug: bool = Field(default=False, description="Enable debug mode")
        secret_key: str = Field(initial=lambda: "generated")
        port: int = Field(gt=0, initial=lambda: 8000)
        hosts: list[str] = Field(default_factory=lambda: ["localhost"])
        api_key: str = Field(...)
        database_url: str
        sentry_dsn: str | None

    assert AppConfig.generate_json(database_url="postgres://", unknown="x") == (
        "{\n"
        '  "debug": false,\n'
        '  "secret_key": "generated",\n'
        '  "port": 8000,\n'
        '  "hosts": [\n'
        '    "localhost"\n'
        "  ],\n"
        '  "api_key": "",\n'
        '  "database_url": "postgres://",\n'
        '  "sentry_dsn": null\n'
        "}"
    )


def test_generate_json_prefers_initial_over_default() -> None:
    class AppConfig(GoodConf):
        secret_key: str = Field(default="default", initial=lambda: "generated")

    assert AppConfig.generate_json() == '{\n  "secret_key": "generated"\n}'


def test_generate_json_non_callable_initial() -> None:
    class AppConfig(GoodConf):
        secret_key: str = Field(initial="generated")  # type: ignore[arg-type]

    with pytest.raises(TypeError) as exc_info:
        AppConfig.generate_json()

    assert str(exc_info.value) == "Initial value for `secret_key` must be a callable."


def test_json_schema_excludes_initial() -> None:
    class AppConfig(GoodConf):
        secret_key: str = Field(default="default", initial=lambda: "generated")

    assert AppConfig.model_json_schema()["properties"]["secret_key"] == {
        "default": "default",
        "title": "Secret Key",
        "type": "string",
    }


def test_generate_yaml() -> None:
    class AppConfig(GoodConf):
        """Configuration for My App"""

        debug: bool = Field(default=False, description="Enable debug mode")
        secret_key: str = Field(initial=lambda: "generated", description="Signing key")
        hosts: list[str] = Field(default_factory=lambda: ["localhost"])
        mode: t.Literal["dev", "prod"] = "dev"
        database_url: str
        sentry_dsn: str | None

    assert AppConfig.generate_yaml() == (
        "\n"
        "# Configuration for My App\n"
        "\n"
        "\n"
        "# Enable debug mode\n"
        "debug: false\n"
        "\n"
        "# Signing key\n"
        "secret_key: generated\n"
        "hosts:\n"
        "- localhost\n"
        "mode: dev\n"
        "database_url: ''\n"
        "sentry_dsn: ~\n"
    )


def test_generate_yaml_without_docstring() -> None:
    class AppConfig(GoodConf):
        debug: bool = Field(default=False, description="Enable debug mode")
        database_url: str

    assert AppConfig.generate_yaml() == (
        "\n# Enable debug mode\ndebug: false\ndatabase_url: ''\n"
    )


def test_generate_yaml_override() -> None:
    class AppConfig(GoodConf):
        debug: bool = False
        database_url: str

    assert AppConfig.generate_yaml(database_url="postgres://", unknown="x") == (
        "debug: false\ndatabase_url: postgres://\n"
    )


def test_generate_toml() -> None:
    class AppConfig(GoodConf):
        """Configuration for My App"""

        debug: bool = False
        secret_key: str = Field(initial=lambda: "generated", description="Signing key")
        port: int = Field(default=8000, description="Listen port")
        hosts: list[str] = Field(default_factory=lambda: ["localhost"])
        mode: t.Literal["dev", "prod"] = "dev"
        database_url: str

    assert AppConfig.generate_toml() == (
        "# Configuration for My App\n"
        "debug = false\n"
        'secret_key = "generated" # Signing key\n'
        "port = 8000 # Listen port\n"
        'hosts = ["localhost"]\n'
        'mode = "dev"\n'
        'database_url = ""\n'
    )


def test_generate_toml_without_docstring() -> None:
    class AppConfig(GoodConf):
        database_url: str = Field(description="Database DSN")

    assert AppConfig.generate_toml() == 'database_url = "" # Database DSN\n'


def test_generate_toml_override() -> None:
    class AppConfig(GoodConf):
        debug: bool = False
        database_url: str

    assert AppConfig.generate_toml(database_url="postgres://", unknown="x") == (
        'debug = false\ndatabase_url = "postgres://"\n'
    )


def test_generate_toml_bool_description() -> None:
    class AppConfig(GoodConf):
        debug: bool = Field(default=False, description="Enable debug mode")

    assert AppConfig.generate_toml() == "debug = false # Enable debug mode\n"


def test_generate_toml_none() -> None:
    """TOML has no null, so None fields are listed in a comment, not written.

    https://github.com/lincolnloop/goodconf/issues/148
    """

    class AppConfig(GoodConf):
        """Configuration for My App"""

        debug: bool = False
        database_url: str
        sentry_dsn: str | None = Field(default=None, description="Error reporting DSN")
        timeout: int | None = None

    assert AppConfig.generate_toml() == (
        "# Configuration for My App\n"
        "debug = false\n"
        'database_url = ""\n'
        "\n"
        "# Not set, defaults to None:\n"
        "# - sentry_dsn: Error reporting DSN\n"
        "# - timeout\n"
    )


def test_generate_toml_multiline_docstring() -> None:
    class AppConfig(GoodConf):
        """Configuration for My App\nSecond line"""

        a: str = "x"

    assert AppConfig.generate_toml() == (
        '# Configuration for My App\n# Second line\na = "x"\n'
    )


def test_generate_toml_multiline_description() -> None:
    class AppConfig(GoodConf):
        a: str = Field(default="x", description="First line\n\nThird line")
        b: str = Field(default="y", description="Single line\n")

    assert AppConfig.generate_toml() == (
        '# First line\n#\n# Third line\na = "x"\nb = "y" # Single line\n'
    )


def test_generate_toml_multiline_description_tables() -> None:
    class AppConfig(GoodConf):
        DEBUG: bool = Field(default=False, description="Enable debug mode")
        LOG_LEVELS: dict[str, str] = Field(
            default={"django": "INFO", "myapp": "DEBUG"},
            description="Log level per logger.\nKeys are logger names.",
        )
        SERVERS: list[dict[str, str]] = Field(
            default=[{"host": "a.example.com"}, {"host": "b.example.com"}],
            description="Upstream servers.\nTried in order.",
        )

    assert AppConfig.generate_toml() == (
        "DEBUG = false # Enable debug mode\n"
        "\n"
        "[LOG_LEVELS]\n"
        "# Log level per logger.\n"
        "# Keys are logger names.\n"
        'django = "INFO"\n'
        'myapp = "DEBUG"\n'
        "\n"
        "[[SERVERS]]\n"
        "# Upstream servers.\n"
        "# Tried in order.\n"
        'host = "a.example.com"\n'
        "\n"
        "[[SERVERS]]\n"
        'host = "b.example.com"\n'
    )


def test_generate_toml_unicode_line_separator_stays_inline() -> None:
    class AppConfig(GoodConf):
        a: str = Field(default="x", description="First\u2028Second")

    assert AppConfig.generate_toml() == 'a = "x" # First\u2028Second\n'


def test_generate_toml_none_multiline_description() -> None:
    class AppConfig(GoodConf):
        c: str | None = Field(default=None, description="First line\nsecond = 'line'")

    assert AppConfig.generate_toml() == (
        "\n# Not set, defaults to None:\n# - c: First line\n#   second = 'line'\n"
    )


def test_generated_toml_multiline_comments_load(tmp_path: Path) -> None:
    class AppConfig(GoodConf):
        """Configuration for My App\nSecond line"""

        a: str = Field(default="x", description="First line\nSecond line")
        c: str | None = Field(default=None, description="First line\nsecond = 'line'")
        e: dict[str, str] = Field(default={"k": "w"}, description="Table e\nSecond")
        servers: list[dict[str, str]] = Field(
            default=[{"host": "a"}, {"host": "b"}], description="Servers\nIn order"
        )

    path = tmp_path / "app.toml"
    path.write_text(AppConfig.generate_toml())
    config = AppConfig()
    config.load(str(path))

    assert config.model_dump() == {
        "a": "x",
        "c": None,
        "e": {"k": "w"},
        "servers": [{"host": "a"}, {"host": "b"}],
    }


@pytest.mark.parametrize(
    ("filename", "method_name"),
    [
        pytest.param("app.json", "generate_json", id="json"),
        pytest.param("app.toml", "generate_toml", id="toml"),
        pytest.param("app.yaml", "generate_yaml", id="yaml"),
    ],
)
def test_generated_file_loads(filename: str, method_name: str, tmp_path: Path) -> None:
    class AppConfig(GoodConf):
        """Configuration for My App"""

        debug: bool = False
        secret_key: str = Field(initial=lambda: "generated", description="Signing key")
        port: int = Field(default=8000, description="Listen port")
        hosts: list[str] = Field(default_factory=lambda: ["localhost"])
        database_url: str
        sentry_dsn: str | None = None
        statsd_host: str | None

    path = tmp_path / filename
    path.write_text(getattr(AppConfig, method_name)(database_url="postgres://"))
    config = AppConfig()
    config.load(str(path))

    assert config.model_dump() == {
        "debug": False,
        "secret_key": "generated",
        "port": 8000,
        "hosts": ["localhost"],
        "database_url": "postgres://",
        "sentry_dsn": None,
        "statsd_host": None,
    }


def test_generate_markdown() -> None:
    class AppConfig(GoodConf):
        """Configuration for My App"""

        debug: bool = Field(default=False, description="Enable debug mode")
        secret_key: str = Field(initial=lambda: "generated", description="Signing key")
        hosts: list[str] = Field(default_factory=lambda: ["localhost"])
        mode: t.Literal["dev", "prod"] = "dev"
        sentry_dsn: str | None = None
        database_url: str

    assert AppConfig.generate_markdown() == (
        "# Configuration for My App\n"
        "\n"
        "* **debug**\n"
        "  * description: Enable debug mode\n"
        "  * type: `bool`\n"
        "  * default: `False`\n"
        "* **secret_key** _REQUIRED_\n"
        "  * description: Signing key\n"
        "  * type: `str`\n"
        "* **hosts**\n"
        "  * type: `list[str]`\n"
        "* **mode**\n"
        "  * type: `Literal['dev', 'prod']`\n"
        "  * default: `dev`\n"
        "* **sentry_dsn**\n"
        "  * type: `str | None`\n"
        "* **database_url** _REQUIRED_\n"
        "  * type: `str`"
    )


def test_generate_markdown_without_docstring() -> None:
    class AppConfig(GoodConf):
        port: int = 8000

    assert AppConfig.generate_markdown() == (
        "* **port**\n  * type: `int`\n  * default: `8000`"
    )


def test_generate_env() -> None:
    class AppConfig(GoodConf):
        """Configuration for My App"""

        debug: bool = Field(default=False, description="Enable debug mode")
        secret_key: str = Field(initial=lambda: "generated", description="Signing key")
        port: int = 8000
        database_url: str

    assert AppConfig.generate_env(database_url="postgres://") == (
        "# Configuration for My App\n"
        "\n"
        "# Enable debug mode\n"
        "DEBUG=false\n"
        "# Signing key\n"
        'SECRET_KEY="generated"\n'
        "PORT=8000\n"
        'DATABASE_URL="postgres://"\n'
    )


def test_generate_env_without_docstring() -> None:
    class AppConfig(GoodConf):
        a: str = "x"

    assert AppConfig.generate_env() == 'A="x"\n'


def test_generate_env_multiline_description() -> None:
    class AppConfig(GoodConf):
        a: str = Field(default="x", description="First line\nSecond line")

    assert AppConfig.generate_env() == '# First line\n# Second line\nA="x"\n'


def test_generate_env_none() -> None:
    class AppConfig(GoodConf):
        debug: bool = False
        sentry_dsn: str | None = Field(default=None, description="Error reporting DSN")
        timeout: int | None = None

    assert AppConfig.generate_env() == (
        "DEBUG=false\n"
        "\n"
        "# Not set, defaults to None:\n"
        "# - SENTRY_DSN: Error reporting DSN\n"
        "# - TIMEOUT\n"
    )


def test_generate_env_escapes_strings() -> None:
    class AppConfig(GoodConf):
        a: str = 'say "hi"\\now\nnext'

    assert AppConfig.generate_env() == 'A="say \\"hi\\"\\\\now\\nnext"\n'


def test_generate_env_complex_values() -> None:
    class Db(BaseModel):
        host: str = "localhost"

    class AppConfig(GoodConf):
        hosts: list[str] = Field(default_factory=lambda: ["a", "b"])
        db: Db = Db()

    assert AppConfig.generate_env() == (
        'HOSTS="[\\"a\\", \\"b\\"]"\nDB="{\\"host\\": \\"localhost\\"}"\n'
    )


@pytest.mark.parametrize(
    ("config_dict", "expected", "field"),
    [
        pytest.param(
            {"env_prefix": "app_"}, 'APP_A="x"\n', Field(default="x"), id="prefix"
        ),
        pytest.param({}, 'OTHER="x"\n', Field(default="x", alias="other"), id="alias"),
        pytest.param(
            {},
            'FIRST="x"\n',
            Field(default="x", validation_alias=AliasChoices("first", "second")),
            id="alias-choices",
        ),
        pytest.param(
            {},
            'NESTED="[\\"x\\"]"\n',
            Field(default="x", validation_alias=AliasPath("nested", 0)),
            id="alias-path",
        ),
        pytest.param(
            {"env_prefix": "app_"},
            'OTHER="x"\n',
            Field(default="x", alias="other"),
            id="prefix-skips-alias",
        ),
        pytest.param(
            {"env_prefix": "app_", "env_prefix_target": "alias"},
            'A="x"\n',
            Field(default="x"),
            id="prefix-target-alias-skips-name",
        ),
        pytest.param(
            {"env_prefix": "app_", "env_prefix_target": "alias"},
            'APP_OTHER="x"\n',
            Field(default="x", alias="other"),
            id="prefix-target-alias",
        ),
        pytest.param(
            {"env_prefix": "app_", "env_prefix_target": "all"},
            'APP_OTHER="x"\n',
            Field(default="x", alias="other"),
            id="prefix-target-all",
        ),
        pytest.param(
            {"case_sensitive": True, "env_prefix": "App_"},
            'App_a="x"\n',
            Field(default="x"),
            id="case-sensitive",
        ),
    ],
)
def test_generate_env_keys(
    config_dict: GoodConfConfigDict, expected: str, field: t.Any
) -> None:
    class AppConfig(GoodConf):
        model_config = config_dict

        a: str = field

    assert AppConfig.generate_env() == expected


def test_generated_env_file_loads(tmp_path: Path) -> None:
    class AppConfig(GoodConf):
        """Configuration for My App"""

        model_config = GoodConfConfigDict(env_prefix="app_")

        debug: bool = False
        secret_key: str = Field(initial=lambda: "generated", description="Signing key")
        port: int = 8000
        hosts: list[str] = Field(default_factory=lambda: ["localhost"])
        quote: str = 'say "hi"'
        database_url: str
        sentry_dsn: str | None = None

    path = tmp_path / ".env"
    path.write_text(AppConfig.generate_env(database_url="postgres://"))
    config = AppConfig(_env_file=str(path))

    assert config.model_dump() == {
        "debug": False,
        "secret_key": "generated",
        "port": 8000,
        "hosts": ["localhost"],
        "quote": 'say "hi"',
        "database_url": "postgres://",
        "sentry_dsn": None,
    }


def test_generate_env_scalar_values() -> None:
    class AppConfig(GoodConf):
        path: Path = Path("/srv/app")
        when: dt.datetime = dt.datetime(2020, 1, 2, 3, 4, 5, tzinfo=dt.UTC)
        amount: Decimal = Decimal("1.50")
        color: Color = Color.RED

    assert AppConfig.generate_env() == (
        'PATH="/srv/app"\nWHEN="2020-01-02T03:04:05Z"\nAMOUNT="1.50"\nCOLOR="red"\n'
    )


def test_generate_env_none_multiline_description() -> None:
    class AppConfig(GoodConf):
        a: str | None = Field(default=None, description="First line\nsecond=line")

    assert AppConfig.generate_env() == (
        "# Not set, defaults to None:\n# - A: First line\n#   second=line\n"
    )


def test_generate_env_escapes_carriage_return() -> None:
    class AppConfig(GoodConf):
        a: str = "one\rtwo"

    assert AppConfig.generate_env() == 'A="one\\rtwo"\n'


def test_generated_env_file_loads_values(tmp_path: Path) -> None:
    class AppConfig(GoodConf):
        model_config = GoodConfConfigDict(env_prefix="app_")

        aliased: str = Field(default="gen", alias="other")
        amount: Decimal = Decimal("1.50")
        color: Color = Color.RED
        nested: str = Field(
            default="deep", validation_alias=AliasPath("outer", "inner")
        )
        path: Path = Path("/srv/app")
        returns: str = "one\rtwo"
        when: dt.datetime = dt.datetime(2020, 1, 2, 3, 4, 5, tzinfo=dt.UTC)

    path = tmp_path / ".env"
    path.write_text(AppConfig.generate_env())
    config = AppConfig(_env_file=str(path))

    assert config.model_dump() == {
        "aliased": "gen",
        "amount": Decimal("1.50"),
        "color": Color.RED,
        "nested": "deep",
        "path": Path("/srv/app"),
        "returns": "one\rtwo",
        "when": dt.datetime(2020, 1, 2, 3, 4, 5, tzinfo=dt.UTC),
    }


def test_generate_env_shared_alias_path_head() -> None:
    class AppConfig(GoodConf):
        db_host: str = Field(
            default="localhost", validation_alias=AliasPath("db", "host")
        )
        db_port: int = Field(default=5432, validation_alias=AliasPath("db", "port"))

    assert AppConfig.generate_env() == (
        'DB="{\\"host\\": \\"localhost\\", \\"port\\": 5432}"\n'
    )


def test_generated_env_shared_alias_path_head_loads(tmp_path: Path) -> None:
    class AppConfig(GoodConf):
        db_host: str = Field(
            default="localhost", validation_alias=AliasPath("db", "host")
        )
        db_port: int = Field(default=5432, validation_alias=AliasPath("db", "port"))

    path = tmp_path / ".env"
    path.write_text(AppConfig.generate_env(db_host="example.com", db_port=6000))
    config = AppConfig(_env_file=str(path))

    assert config.model_dump() == {"db_host": "example.com", "db_port": 6000}


def test_generate_env_docstring_all_none() -> None:
    class AppConfig(GoodConf):
        """Configuration for My App"""

        a: str | None = None

    assert AppConfig.generate_env() == (
        "# Configuration for My App\n\n# Not set, defaults to None:\n# - A\n"
    )


def test_generated_env_shared_alias_path_index_loads(tmp_path: Path) -> None:
    class AppConfig(GoodConf):
        primary: str = Field(default="a", validation_alias=AliasPath("hosts", 0))
        replica: str = Field(default="b", validation_alias=AliasPath("hosts", 1))

    path = tmp_path / ".env"
    path.write_text(AppConfig.generate_env(primary="one", replica="two"))
    config = AppConfig(_env_file=str(path))

    assert config.model_dump() == {"primary": "one", "replica": "two"}
