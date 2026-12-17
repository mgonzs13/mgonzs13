from __future__ import annotations

import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import update_cards as cards  # noqa: E402


def svg_text(svg: str) -> str:
    root = ET.fromstring(svg)
    return " ".join(root.itertext())


class AggregateTests(unittest.TestCase):
    def test_aggregate_repo_stats_sums_stars_forks_and_repos(self) -> None:
        repos = [
            {"full_name": "mgonzs13/ros2_rover", "stargazers_count": 97, "forks_count": 24},
            {"full_name": "AI4ROS/yolo_ros", "stargazers_count": 1172, "forks_count": 280},
            {"full_name": "OmniPlanning/omni_plan", "stargazers_count": 16, "forks_count": 1},
        ]

        stats = cards.aggregate_repo_stats(repos)

        self.assertEqual(stats, {"stars": 1285, "forks": 305, "repos": 3})

    def test_top_languages_merges_bytes_and_sorts_by_size(self) -> None:
        language_maps = [
            {"Python": 300, "C++": 100},
            {"Python": 100, "Rust": 100, "C++": 0},
        ]

        self.assertEqual(
            cards.top_languages(language_maps, limit=2),
            [
                {"name": "Python", "bytes": 400, "percent": 66.7},
                {"name": "C++", "bytes": 100, "percent": 16.7},
            ],
        )

    def test_top_languages_handles_no_data(self) -> None:
        self.assertEqual(cards.top_languages([], limit=6), [])


class SvgRenderingTests(unittest.TestCase):
    def test_render_stats_svg_is_valid_and_shows_formatted_metrics(self) -> None:
        svg = cards.render_stats_svg(
            {"stars": 2118, "forks": 418, "repos": 45, "followers": 234},
            "light",
        )

        text = svg_text(svg)
        self.assertIn("GitHub Stats", text)
        self.assertIn("2,118", text)
        self.assertIn("418", text)
        self.assertIn("45", text)
        self.assertIn("234", text)
        ET.fromstring(cards.render_stats_svg({"stars": 1, "forks": 0, "repos": 1, "followers": 0}, "dark"))

    def test_render_languages_svg_is_valid_and_shows_percentages(self) -> None:
        languages = [
            {"name": "Python", "bytes": 400, "percent": 66.7},
            {"name": "C++", "bytes": 200, "percent": 33.3},
        ]

        text = svg_text(cards.render_languages_svg(languages, "light"))

        self.assertIn("Top Languages", text)
        self.assertIn("Python", text)
        self.assertIn("66.7%", text)
        self.assertIn("C++", text)
        self.assertIn("33.3%", text)
        ET.fromstring(cards.render_languages_svg([], "dark"))

    def test_render_org_card_svg_is_valid_and_shows_identity_stats_and_repos(self) -> None:
        org_data = {
            "login": "AI4ROS",
            "display_name": "AI4ROS",
            "tagline": "ROS 2 packages bringing perception and LLM capabilities to robots.",
            "stats": {"stars": 1584, "forks": 359, "repos": 2},
            "repos": [
                {
                    "name": "yolo_ros",
                    "stars": 1172,
                    "description": "Ultralytics YOLO models for ROS 2.",
                    "language": "C++",
                },
                {
                    "name": "llama_ros",
                    "stars": 267,
                    "description": "llama.cpp GGUF LLMs for ROS 2.",
                    "language": "C++",
                },
            ],
            "avatar_uri": "data:image/png;base64,AAAA",
        }

        svg = cards.render_org_card_svg(org_data, "light")
        text = svg_text(svg)

        self.assertIn("AI4ROS", text)
        self.assertIn("1,584", text)
        self.assertIn("359", text)
        self.assertIn("2", text)
        self.assertIn("yolo_ros", text)
        self.assertIn("1,172", text)
        self.assertIn("Ultralytics YOLO models for ROS 2.", text)
        self.assertIn("data:image/png;base64,AAAA", svg)
        ET.fromstring(cards.render_org_card_svg(org_data, "dark"))

class UpdateCardsTests(unittest.TestCase):
    class FakeClient:
        def __init__(self) -> None:
            self.language_requests: list[tuple[str, str]] = []

        def get_user(self, username: str) -> dict:
            return {"login": username, "followers": 234}

        def get_user_repos(self, username: str) -> list[dict]:
            return [
                {
                    "name": "ros2_rover",
                    "full_name": "mgonzs13/ros2_rover",
                    "stargazers_count": 97,
                    "forks_count": 24,
                    "fork": False,
                },
                {
                    "name": "forked_repo",
                    "full_name": "mgonzs13/forked_repo",
                    "stargazers_count": 999,
                    "forks_count": 99,
                    "fork": True,
                },
            ]

        def get_org_repos(self, org: str) -> list[dict]:
            if org == "AI4ROS":
                return [
                    {
                        "name": "yolo_ros",
                        "full_name": "AI4ROS/yolo_ros",
                        "stargazers_count": 1172,
                        "forks_count": 280,
                        "fork": False,
                        "description": "Ultralytics YOLO for ROS 2",
                        "language": "C++",
                    },
                    {
                        "name": "not_mine",
                        "full_name": "AI4ROS/not_mine",
                        "stargazers_count": 500,
                        "forks_count": 50,
                        "fork": False,
                    },
                ]
            if org == "OmniPlanning":
                return [
                    {
                        "name": "omni_plan",
                        "full_name": "OmniPlanning/omni_plan",
                        "stargazers_count": 16,
                        "forks_count": 1,
                        "fork": False,
                        "description": "ROS 2 task planning and execution",
                        "language": "Python",
                    }
                ]
            return []

        def get_languages(self, owner: str, name: str) -> dict:
            self.language_requests.append((owner, name))
            data = {
                ("mgonzs13", "ros2_rover"): {"Python": 500},
                ("AI4ROS", "yolo_ros"): {"C++": 900, "Python": 100},
                ("OmniPlanning", "omni_plan"): {"Python": 200},
            }
            return data.get((owner, name), {})

        def get_org_avatar(self, org: str) -> bytes:
            return b"\x89PNG\r\n\x1a\n"

    def config(self) -> dict:
        return {
            "username": "mgonzs13",
            "organizations": {
                "AI4ROS": ["yolo_ros"],
                "OmniPlanning": ["omni_plan"],
            },
        }

    def test_update_cards_writes_light_and_dark_assets_for_curated_repos(self) -> None:
        client = self.FakeClient()
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            cards.update_cards(
                client,
                self.config(),
                out_dir,
            )

            expected = {
                "stats-light.svg",
                "stats-dark.svg",
                "languages-light.svg",
                "languages-dark.svg",
                "org-ai4ros-light.svg",
                "org-ai4ros-dark.svg",
                "org-omniplanning-light.svg",
                "org-omniplanning-dark.svg",
            }
            self.assertEqual({p.name for p in out_dir.iterdir()}, expected)
            for path in out_dir.iterdir():
                ET.fromstring(path.read_text(encoding="utf-8"))

            stats_text = svg_text((out_dir / "stats-light.svg").read_text(encoding="utf-8"))
            self.assertIn("1,285", stats_text)
            self.assertIn("305", stats_text)
            self.assertIn("234", stats_text)
            self.assertNotIn("999", stats_text)
            self.assertNotIn("500", stats_text)

            languages_text = svg_text(
                (out_dir / "languages-light.svg").read_text(encoding="utf-8")
            )
            self.assertIn("C++", languages_text)
            self.assertIn("52.9%", languages_text)
            self.assertIn("Python", languages_text)
            self.assertIn("47.1%", languages_text)

            self.assertEqual(
                sorted(client.language_requests),
                [
                    ("AI4ROS", "yolo_ros"),
                    ("OmniPlanning", "omni_plan"),
                    ("mgonzs13", "ros2_rover"),
                ],
            )

            ai4ros_svg = (out_dir / "org-ai4ros-light.svg").read_text(encoding="utf-8")
            ai4ros_text = svg_text(ai4ros_svg)
            self.assertIn("AI4ROS", ai4ros_text)
            self.assertIn("yolo_ros", ai4ros_text)
            self.assertIn("1,172", ai4ros_text)
            self.assertNotIn("not_mine", ai4ros_text)
            self.assertIn("data:image/png;base64,", ai4ros_svg)

            omni_text = svg_text(
                (out_dir / "org-omniplanning-light.svg").read_text(encoding="utf-8")
            )
            self.assertIn("OmniPlanning", omni_text)
            self.assertIn("omni_plan", omni_text)

    def test_update_cards_fails_when_curated_repo_is_missing(self) -> None:
        client = self.FakeClient()
        config = {"username": "mgonzs13", "organizations": {"AI4ROS": ["ghost_repo"]}}
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "ghost_repo"):
                cards.update_cards(client, config, Path(tmp))


if __name__ == "__main__":
    unittest.main()
