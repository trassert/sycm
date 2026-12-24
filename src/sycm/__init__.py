import tomllib
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import yaml

__all__ = ["ConfigManager", "ConfigSection", "__version__"]


def _get_version() -> str:
    """Return the package version from installed metadata or pyproject.toml."""
    try:
        return version("sycm")
    except PackageNotFoundError:
        pyproject = Path(__file__).resolve().parents[2] / "pyproject.toml"
        if pyproject.exists():
            with pyproject.open("rb") as f:
                return tomllib.load(f)["project"]["version"]
        return "unknown"


__version__ = _get_version()


class ConfigSection(dict):
    def __init__(self, data, default=None):
        super().__init__(data)
        self._default = default or {}
        for k, v in data.items():
            self[k] = (
                ConfigSection(v, self._default.get(k))
                if isinstance(v, dict)
                else [ConfigSection(i) if isinstance(i, dict) else i for i in v]
                if isinstance(v, list)
                else v
            )

    def __getattr__(self, key):
        if key in self:
            return self[key]
        if key in self._default:
            v = self._default[key]
            return ConfigSection(v) if isinstance(v, dict) else v
        msg = f"'{type(self).__name__}' has no attribute '{key}'"
        raise AttributeError(msg)


def _merge_missing(data: dict, defaults: dict) -> bool:
    """Recursively add keys missing from ``data`` using ``defaults``."""
    changed = False
    for key, default_value in defaults.items():
        if key not in data:
            data[key] = default_value
            changed = True
        elif isinstance(data[key], dict) and isinstance(default_value, dict):
            changed |= _merge_missing(data[key], default_value)
    return changed


class ConfigManager:
    def __init__(
        self,
        path: str | Path,
        defaults: str | Path | None = None,
        *,
        encoding: str = "utf-8",
        fill_defaults: bool = False,
    ):
        """
        Initialize the ConfigManager with a path to the config file and optional defaults.

        Args:
            path (str | Path): Path to the config file.
            defaults (str | Path | None): Path to the defaults config file.
            encoding (str): Encoding used to read and write config files.
                Defaults to "utf-8".
            fill_defaults (bool): If True, every key present in the defaults
                file but missing from the config file is written into the
                config file (recursively). Existing values are never
                overwritten, and the defaults file itself is never modified.
                Defaults to False.

        Raises:
            ValueError: If the config file is missing and no defaults are provided.

        Example:
            ```path/to/config.yaml
            some_value: "i am steve"
            ```
            >>> config = ConfigManager("path/to/config.yaml", "path/to/defaults.yaml")
            >>> print(config.some_value)
            "i am steve"
        """
        path = Path(path)
        defaults_path = Path(defaults) if defaults else None
        default_text = None
        default_data = None
        if defaults_path and defaults_path.exists():
            default_text = defaults_path.read_text(encoding=encoding)
            default_data = yaml.safe_load(default_text)
        if not path.exists():
            if not defaults_path:
                msg = "defaults required when config file is missing"
                raise ValueError(msg)
            if default_text is None:
                msg = f"defaults file not found: {defaults_path}"
                raise ValueError(msg)
            path.write_text(default_text, encoding=encoding)
        data = yaml.safe_load(path.read_text(encoding=encoding)) or {}
        if (
            fill_defaults
            and isinstance(default_data, dict)
            and _merge_missing(data, default_data)
        ):
            path.write_text(
                yaml.safe_dump(data, allow_unicode=True, sort_keys=False),
                encoding=encoding,
            )
        self._data = ConfigSection(data, default_data)

    def __getattr__(self, key):
        return getattr(self._data, key)
