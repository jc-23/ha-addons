import re

import yaml


def test_config_changelog_and_readme_agree(addon_dir):
    config = yaml.safe_load((addon_dir / "config.yaml").read_text())
    changelog = (addon_dir / "CHANGELOG.md").read_text()
    readme = (addon_dir / "README.md").read_text()

    assert re.search(r"^## (\S+)", changelog, re.M).group(1) == config["version"]
    assert set(config["options"]) == set(config["schema"])
    assert set(re.findall(r"^\| `(\w+)` \|", readme, re.M)) == set(config["options"])


def test_example_profile_encodes(bridge, addon_dir):
    data = yaml.safe_load((addon_dir / "heating_week_profile.yaml.example").read_text())
    for profile in data["profiles"].values():
        for schedule in profile.values():
            assert len(bridge.build_week_profile_frames("Bath", schedule)) == 7
