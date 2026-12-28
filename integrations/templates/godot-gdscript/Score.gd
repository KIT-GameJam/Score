# SPDX-License-Identifier: MIT-0
# Godot 4 GDScript. Add Score.gd as an autoload named Score.
# Set SCORE_API_KEY to your development key before opening the editor.
# For exports, put the key alone in res://score.key and add score.key to
# the non-resource export filter. Browser builds need a reachable HTTPS API.
# Keep score.key out of Git. Players can read keys in exported games.
# See the name screen example at the end of this file.

extends Node

const API_BASE := "@API_BASE@"

# An optional runtime override for games that load configuration themselves.
var api_key := ""


# Look up 3–32 ASCII letters or digits without recording play. Names come back uppercase.
# Check result.has("error") after each await. On HTTP 429, result.error.retry_after
# gives the Retry-After delay in seconds. Let the player keep playing offline.
func player(arcade_name: String) -> Dictionary:
	return await _request("/player?name=" + arcade_name.uri_encode())


# Optional. The first accepted result also confirms the name.
func confirm(arcade_name: String) -> Dictionary:
	return await _request("/player/confirm", {"name": arcade_name})


# At 75% completion, use await Score.progress(name, 75). Only the highest
# whole percentage (0–100) counts toward the jam total.
func progress(arcade_name: String, percent: int) -> Dictionary:
	return await _request("/progress", {"name": arcade_name, "progress": percent})


# Use whole points or counts, milliseconds for time, centimetres for distance,
# and hundredths for percentage or currency. Range ±9007199254740991.
func highscore(arcade_name: String, value: int) -> Dictionary:
	return await _request("/highscore", {"name": arcade_name, "value": value})


# Define first_win in the dashboard before calling await Score.unlock(name, "first_win").
func unlock(arcade_name: String, achievement: String) -> Dictionary:
	return await _request("/achievement", {"name": arcade_name, "achievement": achievement})


func achievements() -> Dictionary:
	return await _request("/achievements")


func leaderboard(limit: int = 25, offset: int = 0) -> Dictionary:
	return await _request("/leaderboard?limit=%d&offset=%d" % [limit, offset])


func _request(path: String, data: Dictionary = {}) -> Dictionary:
	var key := api_key.strip_edges()
	if key.is_empty():
		key = OS.get_environment("SCORE_API_KEY").strip_edges()
	if key.is_empty() and FileAccess.file_exists("res://score.key"):
		key = FileAccess.get_file_as_string("res://score.key").strip_edges()
	if key.is_empty() or "\n" in key or "\r" in key:
		return {"error": {"code": "invalid_key", "message": "Configure a Score key."}}
	var headers := PackedStringArray(["X-API-Key: " + key])
	var method := HTTPClient.METHOD_GET
	var body := ""
	if not data.is_empty():
		headers.append("Content-Type: application/json")
		method = HTTPClient.METHOD_POST
		body = JSON.stringify(data)

	for attempt in range(2):
		var http := HTTPRequest.new()
		# Game-over menus often pause the scene before posting a score.
		http.process_mode = Node.PROCESS_MODE_ALWAYS
		http.timeout = 5.0
		http.max_redirects = 0
		add_child(http)
		var response: Array = []
		if http.request(API_BASE + path, headers, method, body) == OK:
			response = await http.request_completed
		http.queue_free()
		if not response.is_empty() and response[0] == HTTPRequest.RESULT_SUCCESS:
			var status: int = response[1]
			var result = JSON.parse_string(response[3].get_string_from_utf8())
			if status == 200 and result is Dictionary and (
				not path.begins_with("/player")
				or (result.get("name") is String and result.get("played_this_game") is bool)
			):
				return result
			if status < 500 or attempt == 1:
				if not result is Dictionary or not result.get("error") is Dictionary:
					result = {"error": {"code": "invalid_response", "message": "Unexpected Score response."}}
				result.error.status = status
				for header in response[2]:
					if header.to_lower().begins_with("retry-after:"):
						result.error.retry_after = header.get_slice(":", 1).strip_edges().to_int()
				return result
		if attempt == 0:
			await get_tree().create_timer(0.5, true, false, true).timeout
	return {"error": {"code": "network_error", "message": "Score is unreachable."}}


# Ask for a name and whether the player has played this game before.
# Show the text returned by await join_game(text, played_before).
# On Cancel, close the prompt. For a different name, call join_game again.
# Pass true for share only when the player agrees to share the existing results.
#
# func join_game(text: String, played_before: bool, share := false) -> String:
# 	var player := await Score.player(text)
# 	if player.has("error"):
# 		return player.error.message
# 	if player.played_this_game and not played_before and not share:
# 		return "Choose a different name or share the existing results."
# 	var result := await Score.confirm(player.name)
# 	if result.has("error"):
# 		return result.error.message
# 	return "Playing as " + result.name
