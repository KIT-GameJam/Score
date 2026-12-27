# Test scene for the downloaded GDScript. Runs unchanged in a native or web build.
extends Node


func _ready() -> void:
	var score := preload("res://Score.gd").new()
	add_child(score)
	score.api_key = "invalid"
	var rejected := await score.player("Alex")
	score.api_key = ""
	var player := await score.player("Alex")
	var confirmed := await score.confirm("Alex")
	# A game-over overlay can stop gameplay before it submits the result.
	get_tree().paused = true
	Engine.time_scale = 0.0
	var progress := await score.progress("Kim", 75)
	var best := await score.highscore("Alex", 9007199254740991)
	var definitions := await score.achievements()
	var unlocked := await score.unlock("Sam", "first_win")
	var board := await score.leaderboard()
	var retry := await score.progress("Kim", 75)
	var limited := await score.player("Kim")
	var passed: bool = (
		rejected.error.code == "invalid_key" and rejected.error.status == 401
		and player.name == "ALEX" and not player.played_this_game and player.highscore == null
		and confirmed.played_this_game and progress.progress == 75 and not progress.updated
		and int(best.highscore) == 9007199254740991
		and definitions.achievements[0].achievement == "first_win" and unlocked.unlocked
		and int(board.entries[0].value) == 9007199254740991 and not retry.updated
		and limited.error.code == "rate_limited" and limited.error.status == 429
		and limited.error.retry_after > 0
	)
	print("SCORE_TEST_OK" if passed else "SCORE_TEST_FAILED")
	get_tree().quit(0 if passed else 1)
