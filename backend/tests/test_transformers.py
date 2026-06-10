"""Unit tests for the pure transform layer — no network, no DB.

These pin down the data quirks we observed from the real API:
string "Undrafted" sentinels, NaN floats from pandas, ISO-8601 clocks,
home/away encoded in MATCHUP text, and scores only present on scoring plays.
"""

import datetime

from app.ingestion import transformers


def _team_log_row(game_id: str, team_id: int, matchup: str, pts: int) -> dict[str, object]:
    return {
        "GAME_ID": game_id,
        "TEAM_ID": team_id,
        "GAME_DATE": "2023-10-24",
        "MATCHUP": matchup,
        "PTS": pts,
        "FGM": 40,
        "FGA": 88,
        "FG_PCT": 0.455,
        "FG3M": 12,
        "FG3A": 35,
        "FG3_PCT": 0.343,
        "FTM": 27,
        "FTA": 32,
        "FT_PCT": 0.844,
        "OREB": 10,
        "DREB": 33,
        "REB": 43,
        "AST": 29,
        "STL": 7,
        "BLK": 5,
        "TOV": 12,
        "PF": 19,
        "PLUS_MINUS": 12,
    }


class TestSeasonLabel:
    def test_regular(self) -> None:
        assert transformers.season_label(2016) == "2016-17"

    def test_century_rollover(self) -> None:
        assert transformers.season_label(1999) == "1999-00"


class TestGamesFromTeamLogs:
    def test_merges_home_and_away_rows(self) -> None:
        records = [
            _team_log_row("001", 10, "DEN vs. LAL", 119),
            _team_log_row("001", 20, "LAL @ DEN", 107),
        ]
        games, team_stats = transformers.games_from_team_logs(records, season_id=1)
        assert len(games) == 1
        game = games[0]
        assert game["home_team_id"] == 10
        assert game["away_team_id"] == 20
        assert game["home_score"] == 119
        assert game["away_score"] == 107
        assert game["game_date"] == datetime.date(2023, 10, 24)
        assert len(team_stats) == 2

    def test_skips_unpaired_rows(self) -> None:
        records = [_team_log_row("001", 10, "DEN vs. LAL", 119)]
        games, team_stats = transformers.games_from_team_logs(records, season_id=1)
        assert games == []
        assert team_stats == []


class TestParseDraftValue:
    def test_numeric_string(self) -> None:
        assert transformers.parse_draft_value("2015") == 2015

    def test_undrafted_sentinel(self) -> None:
        assert transformers.parse_draft_value("Undrafted") is None

    def test_nan(self) -> None:
        assert transformers.parse_draft_value(float("nan")) is None

    def test_none(self) -> None:
        assert transformers.parse_draft_value(None) is None


class TestParseClock:
    def test_iso_duration(self) -> None:
        assert transformers.parse_clock("PT07M30.00S") == "07:30"

    def test_sub_minute(self) -> None:
        assert transformers.parse_clock("PT00M09.40S") == "00:09"

    def test_garbage_defaults_to_zero(self) -> None:
        assert transformers.parse_clock("") == "00:00"


class TestPbpRows:
    def test_forward_fills_scores_and_nulls_unknown_players(self) -> None:
        records = [
            {
                "actionNumber": 1,
                "period": 1,
                "clock": "PT12M00.00S",
                "actionType": "period",
                "description": "Start",
                "personId": 0,
                "teamId": 0,
                "scoreHome": "",
                "scoreAway": "",
            },
            {
                "actionNumber": 2,
                "period": 1,
                "clock": "PT11M40.00S",
                "actionType": "2pt",
                "description": "Jokic 2PT",
                "personId": 203999,
                "teamId": 1610612743,
                "scoreHome": "2",
                "scoreAway": "",
            },
            {
                "actionNumber": 3,
                "period": 1,
                "clock": "PT11M20.00S",
                "actionType": "rebound",
                "description": "Unknown person",
                "personId": 999999,
                "teamId": 1610612747,
                "scoreHome": "",
                "scoreAway": "",
            },
        ]
        rows = transformers.pbp_rows_from_v3(records, "001", known_player_ids={203999})

        # Score carries forward after the bucket; starts at 0-0.
        assert (rows[0]["home_score"], rows[0]["away_score"]) == (0, 0)
        assert (rows[1]["home_score"], rows[1]["away_score"]) == (2, 0)
        assert (rows[2]["home_score"], rows[2]["away_score"]) == (2, 0)
        # personId 0 and unknown ids must not reach the players FK.
        assert rows[0]["player_id"] is None
        assert rows[1]["player_id"] == 203999
        assert rows[2]["player_id"] is None
        # teamId 0 means "no team" — stored as NULL.
        assert rows[0]["team_id"] is None
