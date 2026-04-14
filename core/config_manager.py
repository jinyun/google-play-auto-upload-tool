import os
import yaml
from typing import Optional, Dict, List
from google_play.models import Profile


class ConfigManager:
    def __init__(self, config_path: str = "config.yaml"):
        self.config_path = config_path
        self._config: Optional[dict] = None
        self._load_config()

    def _load_config(self):
        if os.path.exists(self.config_path):
            with open(self.config_path, 'r', encoding='utf-8') as f:
                self._config = yaml.safe_load(f) or {}
        else:
            self._config = {
                'output_dir': './output',
                'default_timeout': 600,
                'max_retries': 3,
                'poll_interval': 30,
                'profiles': {}
            }
            self.save_config()

    def save_config(self):
        dir_path = os.path.dirname(self.config_path)
        if dir_path:
            os.makedirs(dir_path, exist_ok=True)
        with open(self.config_path, 'w', encoding='utf-8') as f:
            yaml.dump(self._config, f, allow_unicode=True)

    @property
    def output_dir(self) -> str:
        return self._config.get('output_dir', './output')

    @property
    def default_timeout(self) -> int:
        return self._config.get('default_timeout', 600)

    @property
    def poll_interval(self) -> int:
        return self._config.get('poll_interval', 30)

    def get_profiles(self) -> Dict[str, Profile]:
        profiles = {}
        for name, data in self._config.get('profiles', {}).items():
            profiles[name] = Profile.from_dict(name, data)
        return profiles

    def get_profile(self, name: str) -> Optional[Profile]:
        profiles = self.get_profiles()
        return profiles.get(name)

    def add_profile(self, profile: Profile):
        self._config.setdefault('profiles', {})[profile.name] = profile.to_dict()
        self.save_config()

    def update_profile(self, profile: Profile):
        if profile.name in self._config.get('profiles', {}):
            self._config['profiles'][profile.name] = profile.to_dict()
            self.save_config()

    def delete_profile(self, name: str):
        if 'profiles' in self._config and name in self._config['profiles']:
            del self._config['profiles'][name]
            self.save_config()
