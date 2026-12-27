# SPDX-License-Identifier: MIT-0
# Godot 4. Add Score.gd as an autoload named Score. Set SCORE_API_KEY in
# the environment or put the key alone in res://score.key. Ignore this file
# in Git. For web, include score.key in the export's non-resource filters.
#
# var player := await Score.player("Alex")
# if player.has("error"):
#     print(player.error.code)
#     return
# # After the player accepts the name, choose any or all of these.
# await Score.confirm(player.name)
# await Score.progress(player.name, 75)
# await Score.highscore(player.name, 83456)
# await Score.unlock(player.name, "first_win")
#
# @GUIDE@

extends Node

const API_BASE := "@API_BASE@"

# An optional runtime override for games that load configuration themselves.
var api_key := ""


func player(arcade_name: String) -> Dictionary:
	return await _request("/player?name=" + arcade_name.uri_encode())


func confirm(arcade_name: String) -> Dictionary:
	return await _request("/player/confirm", {"name": arcade_name})


func progress(arcade_name: String, percent: int) -> Dictionary:
	return await _request("/progress", {"name": arcade_name, "progress": percent})


func highscore(arcade_name: String, value: int) -> Dictionary:
	return await _request("/highscore", {"name": arcade_name, "value": value})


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
