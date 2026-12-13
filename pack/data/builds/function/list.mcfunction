tellraw @s {"text":"Available builds","color":"gold"}
tellraw @s {"text":"Click a name to insert its placement command, then press Enter.","color":"gray"}
tellraw @s [{"text":"- ","color":"gray"},{"text":"first_keep","color":"aqua","click_event":{"action":"suggest_command","command":"place template builds:first_keep ~ ~ ~"},"hover_event":{"action":"show_text","value":"20x26x18 - click to insert"}}]
tellraw @s [{"text":"- ","color":"gray"},{"text":"first_keep_dock","color":"aqua","click_event":{"action":"suggest_command","command":"place template builds:first_keep_dock ~ ~ ~"},"hover_event":{"action":"show_text","value":"7x14x10 - click to insert"}}]
tellraw @s [{"text":"- ","color":"gray"},{"text":"first_keep_island","color":"aqua","click_event":{"action":"suggest_command","command":"place template builds:first_keep_island ~ ~ ~"},"hover_event":{"action":"show_text","value":"28x15x26 - click to insert"}}]
tellraw @s [{"text":"- ","color":"gray"},{"text":"mushroom_cottage","color":"aqua","click_event":{"action":"suggest_command","command":"place template builds:mushroom_cottage ~ ~ ~"},"hover_event":{"action":"show_text","value":"23x10x23 - click to insert"}}]
tellraw @s {"text":"Combined placements","color":"gold"}
tellraw @s [{"text":"- ","color":"gray"},{"text":"First Keep site","color":"light_purple","click_event":{"action":"suggest_command","command":"execute positioned ~ ~ ~ run function builds:first_keep/place"},"hover_event":{"action":"show_text","value":"execute positioned ~ ~ ~ run function builds:first_keep/place\nIsland bottom is Y=51. From the surface, stand above the north-west corner and run the command at Y=51."}}]
tellraw @s {"text":"Rotate with clockwise_90, 180, or counterclockwise_90 after the coordinates.","color":"gray"}
