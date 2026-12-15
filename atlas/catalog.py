"""Knowledge used to categorise entities, name biomes and build search aliases.

Categories are derived automatically from the game's prefab definitions (tags /
components / recipes) and refined by the explicit tables below for landmarks
that matter on a map.  Names come from the game's STRINGS.NAMES.
"""
import re

CATEGORIES = {
    "boss": "Bosses & boss spawners",
    "landmark": "Landmarks & set pieces",
    "wormhole": "Wormholes",
    "cave_entrance": "Cave entrances",
    "structure": "Structures (natural)",
    "player_structure": "Player structures",
    "resource": "Natural resources",
    "creature": "Creatures & mobs",
    "creature_home": "Creature homes & spawners",
    "ocean": "Ocean entities",
    "item": "Dropped items",
    "player": "Players (last saved)",
    "marker": "Hidden world markers",
    "modded": "Modded entities",
}

# ---------------------------------------------------------------------------
# explicit categories for notable prefabs
EXPLICIT = {
    "wormhole": "wormhole", "wormhole_limited_1": "wormhole",
    "cave_entrance": "cave_entrance", "cave_entrance_open": "cave_entrance", "cave_entrance_ruins": "cave_entrance",
    "cave_exit": "cave_entrance",
    # bosses + boss spawn structures
    "dragonfly": "boss", "dragonfly_spawner": "boss", "beequeen": "boss", "beequeenhive": "boss",
    "beequeenhivegrown": "boss", "klaus": "boss", "klaus_sack": "boss", "deerclops": "boss", "bearger": "boss",
    "moose": "boss", "moose_nesting_ground": "boss", "mooseegg": "boss", "antlion": "boss", "antlion_spawner": "boss",
    "malbatross": "boss", "crabking": "boss", "crabking_spawner": "boss", "minotaur": "boss", "stalker": "boss",
    "stalker_atrium": "boss", "stalker_forest": "boss", "alterguardian_phase1": "boss", "alterguardian_phase2": "boss",
    "alterguardian_phase3": "boss", "toadstool": "boss", "toadstool_cap": "boss", "eyeofterror": "boss",
    "twinofterror1": "boss", "twinofterror2": "boss", "terrarium": "boss", "daywalker": "boss", "daywalker2": "boss",
    "sharkboi": "boss", "mutateddeerclops": "boss", "mutatedbearger": "boss", "mutatedwarg": "boss",
    "lordfruitfly": "boss", "warg": "boss", "spiderqueen": "boss", "leif": "boss", "leif_sparse": "boss",
    "wagboss_robot": "boss", "wagboss_robot_constructionsite": "boss", "lunarthrall_plant": "boss",
    "shadowthrall_hands": "boss", "shadowthrall_horns": "boss", "shadowthrall_wings": "boss",
    "atrium_gate": "boss", "moon_altar_astral_marker_1": "marker", "moon_altar_astral_marker_2": "marker",
    # landmarks / set pieces
    "pigking": "landmark", "multiplayer_portal": "landmark", "multiplayer_portal_moonrock": "landmark",
    "walrus_camp": "creature_home", "moonbase": "landmark", "oasislake": "landmark", "monkeyqueen": "landmark",
    "monkeyisland_portal": "landmark", "hermithouse": "landmark", "hermithouse_construction1": "landmark",
    "hermithouse_construction2": "landmark", "hermithouse_construction3": "landmark", "hermitcrab": "creature",
    "resurrectionstone": "landmark", "statueglommer": "landmark", "critterlab": "landmark", "pond": "structure",
    "pond_mos": "structure", "lava_pond": "landmark", "hotspring": "structure", "moon_fissure": "structure",
    "moon_fissure_plugged": "structure", "moon_altar_rock_glass": "landmark", "moon_altar_rock_seed": "landmark",
    "moon_altar_rock_idol": "landmark", "moon_altar": "landmark", "moon_altar_astral": "landmark",
    "moon_altar_cosmic": "landmark", "junk_pile_big": "landmark", "junk_pile": "resource", "fence_junk": "structure",
    "statuemaxwell": "landmark", "statueharp": "landmark", "statueharp_hedgespawner": "landmark",
    "statue_marble_muse": "structure", "statue_marble_pawn": "structure", "statue_marble": "structure",
    "sculpture_rooknose": "landmark", "sculpture_knighthead": "landmark", "sculpture_bishophead": "landmark",
    "sculpture_rookbody": "landmark", "sculpture_knightbody": "landmark", "sculpture_bishopbody": "landmark",
    "marblepillar": "structure", "marbletree": "resource", "skeleton": "structure", "scorched_skeleton": "structure",
    "gravestone": "structure", "mound": "structure", "pigtorch": "structure", "pighead": "structure", "mermhead": "structure",
    "gargoyle_houndatk": "structure", "gargoyle_hounddeath": "structure", "gargoyle_werepighowl": "structure",
    "charlie_stage_post": "structure", "charlie_lecturn": "landmark", "stagehand": "landmark",
    "sanityrock": "structure", "insanityrock": "structure", "wanderingtrader": "landmark", "oceanwhirlbigportal": "landmark",
    "wagstaff_machinery_marker": "marker", "terrariumchest": "landmark", "balatro_machine": "landmark",
    "livingtree": "structure", "chessjunk1": "structure", "chessjunk2": "structure", "chessjunk3": "structure",
    "trap_starfish": "creature", "lightninggoatherd": "marker", "beefaloherd": "marker", "penguinherd": "marker",
    "deerspawningground": "marker", "domesticplantherd": "marker",
    "pirate_flag_pole": "structure", "monkeypillar": "structure", "monkeyhut": "creature_home",
    "dock_woodposts": "structure", "boat_pirate": "structure", "boat_otterden": "creature_home",
    "otterden": "creature_home", "wobster_den": "creature_home", "moonglass_wobster_den": "creature_home",
    "rabbitkinghorn_container": "landmark", "shadow_container": "player_structure",
    "beebox_hermit": "landmark", "meatrack_hermit": "landmark",
    "chester_eyebone": "item", "chester": "creature", "glommer": "creature", "glommerflower": "item",
    "messagebottle": "item", "underwater_salvageable": "ocean", "sunkenchest": "ocean",
    "oceanfish_shoalspawner": "ocean", "waterplant": "ocean", "bullkelp_plant": "ocean", "seastack": "ocean",
    "saltstack": "ocean", "oceantree": "ocean", "watertree_pillar": "ocean", "watertree_root": "ocean",
    "oceanvine": "ocean", "oceanvine_cocoon": "ocean", "oceanvine_deco": "ocean", "cookiecutter": "ocean",
    "cookiecutter_spawner": "ocean", "rock_ice": "resource", "icefishing_hole": "landmark",
    "sharkboi_ice_hazard": "ocean", "boatfragment03": "ocean", "boatfragment04": "ocean", "boatfragment05": "ocean",
    "seastack_spawner_rough": "marker", "seastack_spawner_swell": "marker", "waterplant_spawner_rough": "marker",
    "wobster_den_spawner_shore": "marker", "bullkelp_beachedroot": "resource", "driftwood_log": "resource",
    "dead_sea_bones": "ocean", "singingshell_octave3": "item", "singingshell_octave4": "item",
    "singingshell_octave5": "item", "burntground": "marker", "scorchedground": "marker", "houndbone": "structure",
    "tumbleweed": "resource", "tumbleweedspawner": "marker", "meteorspawner": "marker", "buzzardspawner": "creature_home",
    "spawnpoint_multiplayer": "marker", "spawnpoint_master": "marker", "fireflies": "resource",
    "carrot_planted": "resource", "carrat_planted": "creature", "rock_avocado_bush": "resource",
    "flower": "resource", "flower_evil": "resource", "tentacle": "creature", "hedgehound_bush": "resource",
    "smallghost": "creature", "farm_soil": "player_structure", "storage_robot": "creature",
    "hermitcrab_marker": "marker", "hermitcrab_marker_fishing": "marker", "hermitcrab_lure_marker": "marker",
    "monkeyisland_portal_debris": "item", "moonrock_pieces": "resource", "moonglass_rock": "resource",
    "trap_bramble": "item", "icehound": "creature", "lightcrab": "creature", "fruitdragon": "creature",
    "mosquito": "creature", "penguin": "creature", "otter": "creature", "catcoon": "creature", "deer": "creature",
    "weed_firenettle": "resource", "weed_forgetmelots": "resource", "weed_ivy": "resource",
    "farm_plant_dragonfruit": "player_structure", "farm_plant_durian": "player_structure",
    "farm_plant_watermelon": "player_structure", "stafflight": "player_structure",
    "hermithouse_construction1": "landmark", "rook": "creature", "pighouse": "creature_home", "rabbit": "creature", "mole": "creature", "bee": "creature",
    "killerbee": "creature", "mosquito": "creature", "butterfly": "creature", "crow": "creature", "robin": "creature",
    "robin_winter": "creature", "canary": "creature", "puffin": "creature",
    "rabbithouse": "creature_home", "treasurechest": "player_structure", "icebox": "player_structure",
    "dragonflychest": "player_structure", "saltbox": "player_structure", "merm": "creature", "stageusher": "creature",
}

NAME_PATTERNS = [
    (r"(tree|bush|mushroom|^grass|sapling|cactus|reeds|^rock\d|boulder|^flower|lichen|stump|fern|plant$|_planted$)", "resource"),
    (r"^(merm|rook|knight|bishop|pigman|spider|hound|bee|killerbee|beefalo|babybeefalo|koalefant|perd|krampus|walrus|"
     r"tallbird|bunnyman|rocky|slurtle|monkey|bat|frog|mosquito|butterfly|crow|robin|canary|puffin)$", "creature"),
]

CREATURE_TAGS = {"monster", "animal", "character", "prey", "smallcreature", "bird", "insect", "hostile",
                 "merm", "pig", "spider", "hound", "largecreature", "walrus", "beefalo", "koalefant", "lightninggoat"}
RESOURCE_TAGS = {"tree", "plant", "boulder", "rock", "renewable", "bush", "stump", "pickable", "lichen", "flower"}

# Display name corrections where STRINGS.NAMES is generic or missing
NAME_OVERRIDES = {
    "grass": "Grass Tuft", "evergreen_sparse": "Lumpy Evergreen", "rock1": "Boulder (flint)",
    "rock2": "Gold Vein Boulder", "rock_flintless": "Boulder (flintless)", "rock_flintless_low": "Boulder (flintless, low)",
    "rock_moon": "Moon Rock Boulder", "cave_entrance": "Plugged Sinkhole (Cave Entrance)",
    "cave_entrance_open": "Sinkhole (Cave Entrance)", "cave_entrance_ruins": "Plugged Sinkhole (Ruins)",
    "spawnpoint_multiplayer": "Player Spawn Point", "spawnpoint_master": "Master Spawn Point",
    "multiplayer_portal": "Florid Postern", "dragonfly_spawner": "Dragonfly Spawner (Magma Field)",
    "antlion_spawner": "Antlion Spawn Point", "crabking_spawner": "Crab King Spawn Point",
    "moose_nesting_ground": "Moose/Goose Nesting Ground", "beequeenhive": "Gigantic Beehive (Bee Queen)",
    "beequeenhivegrown": "Gigantic Beehive (Bee Queen, grown)", "klaus_sack": "Loot Stash (Klaus)",
    "hermithouse_construction1": "Hermit Home (Pearl's house, stage 1)",
    "hermithouse_construction2": "Hermit Home (Pearl's house, stage 2)",
    "hermithouse_construction3": "Hermit Home (Pearl's house, stage 3)", "hermithouse": "Hermit Home (Pearl's house)",
    "hermitcrab": "Pearl (Hermit Crab)", "monkeyqueen": "Queen of Moon Quay", "oasislake": "Oasis Lake",
    "moon_fissure": "Moon Fissure", "seastack_spawner_rough": "Sea Stack spawner (rough ocean)",
    "seastack_spawner_swell": "Sea Stack spawner (swell ocean)", "waterplant_spawner_rough": "Sea Weed spawner",
    "wobster_den_spawner_shore": "Wobster Den spawner", "meteorspawner": "Meteor Field spawner",
    "tumbleweedspawner": "Tumbleweed spawner", "deerspawningground": "No-Eyed Deer spawning ground",
    "lightninggoatherd": "Volt Goat herd centre", "beefaloherd": "Beefalo herd centre", "penguinherd": "Pengull rookery",
    "domesticplantherd": "Domestic plant herd", "buzzardspawner": "Buzzard spawner",
    "cookiecutter_spawner": "Cookie Cutter spawner", "wagstaff_machinery_marker": "Wagstaff machinery spot",
    "statueharp_hedgespawner": "Harp Statue (Hedge spawner)", "moon_altar_astral_marker_1": "Astral altar marker 1",
    "moon_altar_astral_marker_2": "Astral altar marker 2", "hermitcrab_marker": "Pearl marker",
    "hermitcrab_marker_fishing": "Pearl fishing marker", "hermitcrab_lure_marker": "Pearl lure marker",
    "burntground": "Scorched ground (decal)", "scorchedground": "Scorched ground (decal)",
    "domesticplantherd ": "Domestic plant herd", "oceanwhirlbigportal": "Great Whirlpool",
    "rabbitkinghorn_container": "Rabbit King horn container", "pond_mos": "Pond (Marsh)", "cookingrecipecard": "Recipe Card", "pond_cave": "Pond (Cave)",
}

# Extra searchable names: prefab -> list of alternative names / common misnomers
ALIASES = {
    "walrus_camp": ["walrus hut", "walrus igloo", "igloo", "mactusk camp", "mactusk", "walrus"],
    "monkeyqueen": ["monkey island", "moon quay", "moon quay island", "pirate island", "monkey queen"],
    "monkeyisland_portal": ["monkey island", "moon quay", "moon quay island", "unnatural portal"],
    "monkeyhut": ["monkey island", "moon quay", "monkey hut", "prime mate hut"],
    "hermithouse_construction1": ["pearl", "pearls island", "pearl's island", "hermit island", "hermit crab", "hermit home"],
    "hermithouse_construction2": ["pearl", "pearls island", "pearl's island", "hermit island", "hermit crab"],
    "hermithouse_construction3": ["pearl", "pearls island", "pearl's island", "hermit island", "hermit crab"],
    "hermithouse": ["pearl", "pearls island", "pearl's island", "hermit island", "hermit crab"],
    "hermitcrab": ["pearl", "pearls island", "pearl's island", "hermit island", "hermit crab"],
    "cave_entrance": ["caves", "cave", "cave entrance", "sinkhole", "plugged sinkhole", "underground", "cave hole"],
    "cave_entrance_open": ["caves", "cave", "cave entrance", "sinkhole", "open sinkhole"],
    "cave_entrance_ruins": ["caves", "ruins entrance", "sinkhole"],
    "wormhole": ["worm hole", "teleporter", "worm"],
    "multiplayer_portal": ["florid postern", "portal", "spawn portal", "start portal", "spawn"],
    "pigking": ["pig king", "king", "gold trader"],
    "grass": ["grass tuft", "grass tufts", "tuft", "grass plant"],
    "sapling": ["twig", "twigs plant", "saplings"],
    "evergreen": ["tree", "pine tree", "evergreen tree", "trees"],
    "evergreen_sparse": ["tree", "lumpy tree", "lumpy evergreen", "trees"],
    "deciduoustree": ["birchnut tree", "birch tree", "tree", "deciduous tree", "trees"],
    "twiggytree": ["twiggy tree", "tree", "trees"],
    "marsh_tree": ["spiky tree", "marsh tree", "tree"],
    "moon_tree": ["lune tree", "moon tree", "tree"],
    "palmconetree": ["palmcone tree", "palm tree", "tree"],
    "rock1": ["boulder", "rock", "flint boulder", "rocks"],
    "rock2": ["gold", "gold vein", "gold boulder", "gold deposit", "boulder", "rock"],
    "rock_flintless": ["boulder", "rock"],
    "rock_flintless_low": ["boulder", "rock"],
    "rock_moon": ["moon rock", "moonrock", "moon rock boulder", "boulder"],
    "rock_ice": ["mini glacier", "ice", "glacier"],
    "moonglass_rock": ["moon glass", "moonglass", "glass"],
    "flint": ["flint"], "goldnugget": ["gold", "gold nugget"],
    "reeds": ["reed", "reeds", "cut reeds"],
    "cactus": ["cactus", "cacti"], "oasis_cactus": ["cactus", "oasis cactus"],
    "berrybush": ["berry bush", "berries", "berry"], "berrybush2": ["berry bush", "berries", "berry"],
    "berrybush_juicy": ["juicy berry bush", "berry bush", "berries"],
    "red_mushroom": ["mushroom", "red mushroom", "red cap"], "green_mushroom": ["mushroom", "green mushroom", "green cap"],
    "blue_mushroom": ["mushroom", "blue mushroom", "blue cap"],
    "flower": ["flower", "flowers", "petals"], "flower_evil": ["evil flower", "dark petals"],
    "beefalo": ["beefalo", "beef", "buffalo", "bufalo", "beefalos"], "babybeefalo": ["baby beefalo", "beefalo"],
    "rabbithole": ["rabbit hole", "bunny hole", "rabbit"], "rabbit": ["rabbit", "bunny"],
    "spiderden": ["spider den", "spider nest", "spider", "tier 1 spider den"],
    "spiderden_2": ["spider den", "spider nest", "spider"], "spiderden_3": ["spider den", "spider nest", "spider"],
    "moonspiderden": ["shattered spider hole", "moon spider den", "spider den"],
    "pighouse": ["pig house", "pig hut", "pig"], "pigman": ["pig", "pigs", "pig man", "pigman"],
    "mermhouse": ["merm house", "merm hut", "fishermerm hut", "merm"], "merm": ["merm", "fish man"],
    "tallbirdnest": ["tallbird nest", "tall bird nest", "tallbird egg"], "tallbird": ["tall bird", "tallbird"],
    "rabbithouse": ["rabbit hutch", "bunnyman house", "bunny man"], "bunnyman": ["bunnyman", "bunny man"],
    "rocky": ["rock lobster", "rock lobsters"], "lightninggoat": ["volt goat", "volt goats", "lightning goat", "goat"],
    "koalefant_summer": ["koalefant", "koalephant"], "koalefant_winter": ["koalefant", "winter koalefant"],
    "catcoonden": ["hollow stump", "catcoon den", "catcoon"], "catcoon": ["catcoon", "cat"],
    "beehive": ["bee hive", "beehive", "bees"], "wasphive": ["killer bee hive", "killer bees", "wasp hive"],
    "houndmound": ["hound mound", "hound"], "houndbone": ["hound bone", "bones"],
    "moonbase": ["moon stone", "moonstone", "star callers staff", "moon base"],
    "oasislake": ["oasis", "lake", "oasis desert", "oasis lake"],
    "dragonfly_spawner": ["dragonfly", "dragon fly", "magma", "dragonfly arena", "dragonfly desert"],
    "beequeenhive": ["bee queen", "queen bee", "gigantic beehive"], "beequeenhivegrown": ["bee queen", "queen bee"],
    "klaus_sack": ["klaus", "loot stash", "krampus sack", "klaus sack"],
    "antlion_spawner": ["antlion", "ant lion", "sinkhole boss"], "antlion": ["antlion", "ant lion"],
    "crabking": ["crab king", "king crab"], "crabking_spawner": ["crab king", "king crab"],
    "moose_nesting_ground": ["moose", "goose", "moose goose", "moose/goose", "mosling", "nest"],
    "oceanfish_shoalspawner": ["malbatross", "fish shoal", "shoal", "school of fish"],
    "junk_pile_big": ["junkyard", "junk yard", "junk", "wagstaff junkyard", "teetering junk pile", "scrap"],
    "junk_pile": ["junkyard", "junk pile", "junk", "scrap"], "fence_junk": ["junkyard", "junk fence"],
    "statueglommer": ["glommer", "glommer statue", "glommers statue"], "glommer": ["glommer"],
    "chester_eyebone": ["chester", "eye bone", "eyebone"], "chester": ["chester"],
    "critterlab": ["rock den", "critter den", "pet"],
    "resurrectionstone": ["touch stone", "touchstone", "resurrection stone"],
    "moon_fissure": ["moon fissure", "celestial", "fissure"],
    "moon_altar_rock_glass": ["celestial altar", "moon altar", "celestial altar piece", "suspicious moonrock", "celestial champion"],
    "moon_altar_rock_seed": ["celestial altar", "moon altar", "celestial orb", "suspicious moonrock", "celestial champion"],
    "moon_altar_rock_idol": ["celestial altar", "moon altar", "celestial idol", "suspicious moonrock", "celestial champion"],
    "sculpture_rooknose": ["chess piece", "marble sculpture", "suspicious marble", "shadow pieces", "rook"],
    "sculpture_knighthead": ["chess piece", "marble sculpture", "suspicious marble", "shadow pieces", "knight"],
    "sculpture_bishophead": ["chess piece", "marble sculpture", "suspicious marble", "shadow pieces", "bishop"],
    "sculpture_rookbody": ["chess sculpture", "marble sculpture", "shadow pieces", "rook"],
    "sculpture_knightbody": ["chess sculpture", "marble sculpture", "shadow pieces", "knight"],
    "sculpture_bishopbody": ["chess sculpture", "marble sculpture", "shadow pieces", "bishop"],
    "statuemaxwell": ["maxwell statue", "maxwell"], "skeleton": ["skeleton", "bones", "skeletons"],
    "terrarium": ["terrarium", "eye of terror", "twins of terror"],
    "terrariumchest": ["terrarium", "eye of terror", "chest"],
    "lava_pond": ["magma", "lava pool", "lava pond", "dragonfly"],
    "pond": ["pond", "frog pond", "fishing"], "pond_mos": ["pond", "marsh pond", "mosquito pond"],
    "hotspring": ["hot spring", "hotspring", "bath", "lunar hot spring"],
    "tentacle": ["tentacle", "tentacles"], "lichen": ["lichen"], "flower_cave": ["light flower", "light bulb"],
    "marsh_bush": ["spiky bush", "marsh bush"], "carrot_planted": ["carrot", "carrots"],
    "treasurechest": ["chest", "chests", "storage"], "icebox": ["ice box", "fridge", "icebox"],
    "cookpot": ["crock pot", "crockpot", "cook pot"], "researchlab": ["science machine", "science"],
    "researchlab2": ["alchemy engine", "alchemy"], "researchlab3": ["shadow manipulator"],
    "researchlab4": ["prestihatitator"], "firepit": ["fire pit", "campfire"], "tent": ["tent"],
    "wardrobe": ["wardrobe"], "sewing_mannequin": ["mannequin"], "saltlick": ["salt lick"],
    "storage_robot": ["w.o.b.o.t.", "wobot", "storage robot"], "boat": ["boat", "boats"],
    "wanderingtrader": ["wandering trader", "trader", "pig peddler"],
    "seastack": ["sea stack", "seastack", "rock in ocean"], "bullkelp_plant": ["bull kelp", "kelp"],
    "waterplant": ["sea weed", "seaweed", "water plant", "barnacle"],
    "saltstack": ["salt formation", "salt", "salt stack"], "oceantree": ["knobbly tree", "ocean tree"],
    "watertree_pillar": ["great tree trellis", "waterlogged tree", "giant tree"],
    "cookiecutter": ["cookie cutter"], "messagebottle": ["message in a bottle", "bottle"],
    "underwater_salvageable": ["sunken chest", "salvageable", "heavy object"],
    "molehill": ["moleworm", "mole hill", "mole"], "mole": ["moleworm", "mole"],
    "penguin": ["pengull", "penguin"], "icefishing_hole": ["ice fishing", "ice fishing hole"],
    "otterden": ["marotter den", "otter den", "otter"], "otter": ["marotter", "otter"],
    "buzzardspawner": ["buzzard", "buzzards"], "buzzard": ["buzzard"],
    "deer": ["no-eyed deer", "no eyed deer", "deer", "klaus"], "fireflies": ["fireflies", "firefly"],
    "tumbleweed": ["tumbleweed"], "marbletree": ["marble tree", "marble shrub", "marble"],
    "statue_marble_muse": ["marble statue", "marble"], "statue_marble_pawn": ["marble statue", "marble"],
    "marblepillar": ["marble pillar", "marble"], "livingtree": ["totally normal tree", "living tree", "living log"],
    "gravestone": ["grave", "graveyard", "gravestone", "tombstone"], "mound": ["grave", "graveyard", "mound", "dig"],
    "sanityrock": ["obelisk", "sanity rock"], "insanityrock": ["obelisk", "insanity rock"],
    "pigtorch": ["pig torch"], "pighead": ["pig head", "pig head on stick"], "mermhead": ["merm head"],
    "charlie_stage_post": ["stage", "the stage", "charlie stage"], "stagehand": ["stagehand", "end table"],
    "trap_starfish": ["anenemy", "starfish trap"], "glommerflower": ["glommer flower", "glommer's flower"],
    "spawnpoint_multiplayer": ["spawn", "spawn point"], "monkeypillar": ["monkey island", "moon quay", "pillar"],
    "dock_woodposts": ["dock", "monkey island", "moon quay"], "boat_pirate": ["pirate ship", "pirate boat", "boat"],
    "pirate_flag_pole": ["pirate flag", "moon quay", "monkey island"],
    "balatro_machine": ["balatro", "joker", "card machine"],
    "wobster_den": ["wobster", "lobster"], "moonglass_wobster_den": ["lunar wobster", "wobster"],
    "lightcrab": ["bio light crab", "light crab"], "fruitdragon": ["saladmander", "fruit dragon"],
    "trap_bramble": ["bramble trap"], "carrat_planted": ["carrat", "carrot rat"],
    "oceanwhirlbigportal": ["whirlpool", "great whirlpool", "ocean whirlpool", "maelstrom"],
}

# ---------------------------------------------------------------------------
# Biomes from world topology room / task names

ROOM_BIOME = [
    (r"^MoonIsland_Baths", "Lunar Island"), (r"^MoonIsland", "Lunar Island"),
    (r"^MonkeyIsland", "Moon Quay Island"), (r"^HermitcrabIsland", "Pearl's Island"),
    (r"^OceanWhirlBigPortal", "Great Whirlpool Island"),
    (r"LightningBluff", "Oasis Desert"), (r"Badlands|DragonflyArena", "Dragonfly Desert"),
    (r"Deciduous", "Deciduous Forest"), (r"Savanna|BeefalowPlain", "Savanna"),
    (r"Marsh|Mermy|Swamp", "Marsh"), (r"Rocky", "Rockyland"),
    (r"Mosaic", "Mosaic"), (r"Graveyard", "Graveyard"), (r"DeepForest|BGForest|^Forest$|CrappyForest|CrappyDeepForest|ForestMole|SpiderVillage|Clearing", None),
    (r"BGGrass|^Plain$|BarePlain|FlowerPatch|MandrakeHome|Pondopolis|WalrusHut|PigVillage|BeeClearing|Waspnests|PigKingdom|BeeQueenBee|MoonbaseOne|CritterDen|MagicMeadow", None),
]

TILE_BIOME = {
    "FOREST": "Evergreen Forest", "GRASS": "Grasslands", "SAVANNA": "Savanna", "MARSH": "Marsh",
    "ROCKY": "Rockyland", "DIRT": "Barren Land", "DESERT_DIRT": "Desert", "DECIDUOUS": "Deciduous Forest",
    "METEOR": "Lunar Island", "PEBBLEBEACH": "Lunar Island", "MONKEY_GROUND": "Moon Quay Island",
    "MONKEY_DOCK": "Moon Quay Island", "SHELLBEACH": "Pearl's Island", "CHECKER": "Checkerboard Set Piece",
    "CARPET": "Set Piece (carpet)", "CARPET2": "Set Piece (carpet)", "WOODFLOOR": "Set Piece (wood floor)",
    "MOSAIC_GREY": "Mosaic", "MOSAIC_RED": "Mosaic", "MOSAIC_BLUE": "Mosaic", "ROAD": "Cobblestone Road",
    "FARMING_SOIL": "Farm Soil", "OCEAN_ICE": "Ice Floe", "SCALE": "Dragonfly Desert",
    "OCEAN_COASTAL": "Coastal Ocean", "OCEAN_COASTAL_SHORE": "Coastal Ocean", "OCEAN_SWELL": "Swell Ocean",
    "OCEAN_ROUGH": "Rough Ocean", "OCEAN_HAZARDOUS": "Hazardous Ocean (Shipgraveyard)",
    "OCEAN_BRINEPOOL": "Brine Pool (Salt Formations)", "OCEAN_BRINEPOOL_SHORE": "Brine Pool (Salt Formations)",
    "OCEAN_WATERLOG": "Waterlogged (Great Tree Trellis)", "IMPASSABLE": "World Edge",
    "RIFT_MOON": "Lunar Rift", "SHADOW_MARSH": "Marsh", "LUNAR_MARSH": "Marsh",
}

BIOME_ALIASES = {
    "Grasslands": ["grassland", "grass lands", "plains", "meadow", "grass biome"],
    "Savanna": ["savannah", "savana", "beefalo plains"],
    "Deciduous Forest": ["birchnut forest", "deciduous", "birch forest"],
    "Evergreen Forest": ["forest", "evergreen", "pine forest", "woods"],
    "Marsh": ["swamp", "marsh", "bog"],
    "Rockyland": ["rocky land", "rocky", "rockland", "rocks biome", "quarry", "boulder field"],
    "Mosaic": ["mosaic biome"],
    "Dragonfly Desert": ["desert", "badlands", "dragonfly biome", "magma field"],
    "Oasis Desert": ["oasis", "desert", "lightning bluff", "antlion desert"],
    "Lunar Island": ["moon island", "lunar", "moon biome", "lune island"],
    "Moon Quay Island": ["monkey island", "moon quay", "pirate island", "monkey biome"],
    "Pearl's Island": ["pearl island", "pearls island", "hermit island", "hermit crab island"],
    "Great Whirlpool Island": ["whirlpool", "great whirlpool"],
    "Graveyard": ["graves", "cemetery"],
    "Barren Land": ["barren", "dirt"],
    "Coastal Ocean": ["ocean", "sea", "coast", "shallow ocean"],
    "Swell Ocean": ["ocean", "sea", "medium ocean"],
    "Rough Ocean": ["ocean", "sea", "deep ocean"],
    "Hazardous Ocean (Shipgraveyard)": ["ocean", "shipgraveyard", "ship graveyard", "hazardous"],
    "Brine Pool (Salt Formations)": ["brine pool", "salt", "salt formations", "cookie cutter"],
    "Waterlogged (Great Tree Trellis)": ["waterlogged", "great tree", "trellis", "waterlog biome"],
}

# Biomes that only exist in the Caves shard (to explain "not found on the surface")
CAVE_ONLY = {
    "lunar grotto": "Lunar Grotto", "grotto": "Lunar Grotto", "ancient archive": "Ancient Archive",
    "archive": "Ancient Archive", "ruins": "Ruins", "labyrinth": "Labyrinth", "atrium": "Ancient Atrium",
    "mud": "Mud biome", "mushtree forest": "Mushtree Forest", "blue mushtree": "Mushtree Forest",
    "rocky plains": "Rocky Plains", "bat cave": "Bat Cave", "spillagmite": "Spillagmite Forest",
    "toadstool": "Toadstool arena", "fuelweaver": "Ancient Fuelweaver (Atrium)", "ancient guardian": "Ancient Guardian (Labyrinth)",
    "minotaur": "Ancient Guardian (Labyrinth)", "pseudoscience": "Ancient Pseudoscience Station (Ruins)",
    "ancient pseudoscience station": "Ancient Pseudoscience Station (Ruins)", "light flower": "Light Flowers (caves)",
    "slurtle": "Slurtle Mound (caves)", "rock lobster": "Rock Lobster (caves)", "bunnyman": "Bunnyman (caves)",
    "lichen": "Lichen (ruins)", "dust moth": "Dust Moth (Archive)", "cave banana": "Cave Banana Tree",
    "monkey": "Splumonkey (ruins)", "splumonkey": "Splumonkey (ruins)", "depths worm": "Depths Worm",
}

# Bosses: how they appear in a world (for honest search answers)
BOSSES = [
    {"key": "dragonfly", "name": "Dragonfly", "entities": ["dragonfly"], "spawners": ["dragonfly_spawner"],
     "note": "Fixed arena in the Dragonfly Desert. The spawner keeps Dragonfly 'inside' until a player approaches."},
    {"key": "beequeen", "name": "Bee Queen", "entities": ["beequeen"], "spawners": ["beequeenhive", "beequeenhivegrown"],
     "note": "Summoned by harvesting the Gigantic Beehive."},
    {"key": "klaus", "name": "Klaus", "entities": ["klaus"], "spawners": ["klaus_sack"],
     "note": "The Loot Stash appears in winter (despawns later); Klaus spawns when it is opened with Deer Antlers."},
    {"key": "deerclops", "name": "Deerclops", "entities": ["deerclops", "mutateddeerclops"], "spawners": [],
     "note": "Seasonal giant: spawns near a player in winter. Has no fixed location."},
    {"key": "bearger", "name": "Bearger", "entities": ["bearger", "mutatedbearger"], "spawners": [],
     "note": "Seasonal giant: spawns near a player in autumn. Has no fixed location."},
    {"key": "moose", "name": "Moose/Goose", "entities": ["moose", "mooseegg"], "spawners": ["moose_nesting_ground"],
     "note": "Nests at a Moose/Goose nesting ground in spring."},
    {"key": "antlion", "name": "Antlion", "entities": ["antlion"], "spawners": ["antlion_spawner"],
     "note": "Lives in the Oasis Desert during summer."},
    {"key": "malbatross", "name": "Malbatross", "entities": ["malbatross"], "spawners": ["oceanfish_shoalspawner"],
     "note": "Can appear at deep-ocean fish shoals; no fixed spawn."},
    {"key": "crabking", "name": "Crab King", "entities": ["crabking"], "spawners": ["crabking_spawner"],
     "note": "Lives in the brine pool / salt formations area."},
    {"key": "eyeofterror", "name": "Eye of Terror / Twins of Terror", "entities": ["eyeofterror", "twinofterror1", "twinofterror2"],
     "spawners": ["terrarium"], "note": "Summoned with the Terrarium."},
    {"key": "alterguardian", "name": "Celestial Champion", "entities": ["alterguardian_phase1", "alterguardian_phase2", "alterguardian_phase3"],
     "spawners": ["moon_altar_rock_glass", "moon_altar_rock_seed", "moon_altar_rock_idol", "moon_altar_astral_marker_1", "moon_altar_astral_marker_2"],
     "note": "Summoned at the assembled Celestial Altar on Lunar Island. Suspicious moonrocks mark the altar pieces."},
    {"key": "sharkboi", "name": "Frostjaw", "entities": ["sharkboi"], "spawners": ["sharkboi_ice_hazard"],
     "note": "Appears at an ice-fishing hole on the winter ocean ice floe."},
    {"key": "daywalker", "name": "Nightmare Werepig / Scrappy Werepig", "entities": ["daywalker", "daywalker2"],
     "spawners": ["junk_pile_big"], "note": "Scrappy Werepig is found at the Junkyard; Nightmare Werepig in the caves."},
    {"key": "wagboss", "name": "WAGBOSS (Wagstaff robot)", "entities": ["wagboss_robot"], "spawners": ["wagboss_robot_constructionsite"],
     "note": "Lunar/Wagpunk arena boss; location only when its construction site exists."},
    {"key": "lordfruitfly", "name": "Lord of the Fruit Flies", "entities": ["lordfruitfly"], "spawners": [],
     "note": "Spawns near player farms. No fixed location."},
    {"key": "spiderqueen", "name": "Spider Queen", "entities": ["spiderqueen"], "spawners": ["spiderden_3"],
     "note": "Emerges from a tier-3 spider den."},
    {"key": "treeguard", "name": "Treeguard", "entities": ["leif", "leif_sparse"], "spawners": [],
     "note": "Wakes from evergreens when trees are chopped. No fixed location."},
    {"key": "toadstool", "name": "Toadstool", "entities": ["toadstool"], "spawners": ["toadstool_cap"], "note": "Caves only."},
    {"key": "minotaur", "name": "Ancient Guardian", "entities": ["minotaur"], "spawners": [], "note": "Caves only (Labyrinth in the Ruins)."},
    {"key": "stalker", "name": "Ancient Fuelweaver", "entities": ["stalker_atrium"], "spawners": ["atrium_gate"], "note": "Caves only (Ancient Atrium)."},
]


def biome_for_node(node_id: str, dominant_tile: str):
    task = node_id.split(":")[0]
    room = node_id.split(":")[-1]
    for pat, biome in ROOM_BIOME:
        if re.search(pat, room) or (biome in ("Lunar Island", "Oasis Desert", "Dragonfly Desert") and re.search(pat, task)):
            if biome:
                return biome
            break
    return TILE_BIOME.get(dominant_tile)


def classify(prefab: str, info: dict, is_ocean_tile: bool):
    """Return the map category for a prefab instance."""
    cat = EXPLICIT.get(prefab)
    if cat:
        return cat
    if prefab.endswith("_ruinsrespawner_inst"):
        return "marker"
    if info is None:
        return "modded"
    if re.search(r"^dug_|^playbill|^feather_", prefab):
        return "ocean" if is_ocean_tile else "item"
    for pat, c in NAME_PATTERNS:
        if re.search(pat, prefab):
            return "ocean" if is_ocean_tile and c in ("resource", "creature") else c
    tags = set(info.get("tags") or [])
    comps = set(info.get("components") or [])
    p = prefab
    if re.search(r"(spawner|_marker|spawnpoint|_spawn$|herd$)", p) and not info.get("name"):
        return "marker"
    if info.get("craftable") and "structure" in tags:
        return "player_structure"
    if "inventoryitem" in comps:
        return "ocean" if is_ocean_tile else "item"
    if "epic" in tags:
        return "boss"
    if info.get("craftable"):
        return "player_structure"
    if re.search(r"(den|house|hive|nest|hole|mound|hut|burrow|home)$", p) or "childspawner" in comps and "structure" not in tags and "health" not in comps:
        return "ocean" if is_ocean_tile else "creature_home"
    if "health" in comps and ("locomotor" in comps or tags & CREATURE_TAGS):
        return "ocean" if is_ocean_tile else "creature"
    if tags & CREATURE_TAGS:
        return "creature"
    if tags & RESOURCE_TAGS or comps & {"pickable", "workable", "harvestable", "growable", "witherable"}:
        return "ocean" if is_ocean_tile else "resource"
    if "structure" in tags:
        return "structure"
    if not info.get("name"):
        return "marker"
    return "ocean" if is_ocean_tile else "structure"


def wiki_title_guess(prefab, name):
    overrides = {
        "grass": "Grass Tuft", "rock1": "Boulder", "rock2": "Boulder", "rock_flintless": "Boulder",
        "rock_flintless_low": "Boulder", "rock_moon": "Boulder", "cave_entrance": "Sinkhole",
        "cave_entrance_open": "Sinkhole", "evergreen_sparse": "Lumpy Evergreen", "multiplayer_portal": "Florid Postern",
        "dragonfly_spawner": "Dragonfly", "beequeenhive": "Gigantic Beehive", "beequeenhivegrown": "Gigantic Beehive",
        "klaus_sack": "Loot Stash", "antlion_spawner": "Antlion", "crabking_spawner": "Crab King",
        "moose_nesting_ground": "Moose/Goose", "hermithouse_construction1": "Hermit Home",
        "hermithouse_construction2": "Hermit Home", "hermithouse_construction3": "Hermit Home",
        "hermitcrab": "Pearl", "oasislake": "Oasis", "seastack": "Sea Stack", "waterplant": "Sea Weed",
        "moon_altar_rock_glass": "Celestial Altar", "moon_altar_rock_seed": "Celestial Altar",
        "moon_altar_rock_idol": "Celestial Altar", "junk_pile_big": "Junk Pile", "fence_junk": "Junk Fence",
        "spawnpoint_multiplayer": None, "spawnpoint_master": None, "monkeyisland_portal": "Moon Quay",
        "oceanwhirlbigportal": "Whirlpool",
    }
    if prefab in overrides:
        return overrides[prefab]
    return name


# ===========================================================================
# Caves shard
# ===========================================================================
_RELIC = {"ruins_chair": "chair", "ruins_table": "table", "ruins_vase": "vase", "ruins_plate": "plate",
          "ruins_bowl": "bowl", "ruins_chipbowl": "dish"}
CAVE_EXPLICIT = {
    # bosses / boss spawners
    "rocky_boss": "boss", "daywalkerspawningground": "boss", "minotaur_ruinsrespawner_inst": "boss",
    "shadowthrall_centipede_spawner": "boss",
    # creatures and their homes
    "lightflier": "creature", "slurper": "creature", "knight_nightmare": "creature", "rook_nightmare": "creature",
    "bishop_nightmare": "creature", "worm": "creature", "bunnyman": "creature", "rocky": "creature",
    "dropperweb": "creature_home", "lightflier_flower": "resource", "cave_hole": "structure",
    "slurtlehole": "creature_home", "batcave": "creature_home", "batbosscave": "creature_home",
    "monkeybarrel": "creature_home", "spiderhole": "creature_home", "dustmothden": "creature_home",
    "nightmarelight": "structure", "pond_cave": "structure",
    # ruins furniture, statues, walls, fissures
    **{k: "structure" for k in _RELIC},
    "ruins_rubble_chair": "structure", "ruins_rubble_table": "structure", "ruins_rubble_vase": "structure",
    "brokenwall_ruins": "structure", "fissure": "structure", "fissure_lower": "structure",
    "ruins_statue_head": "structure", "ruins_statue_head_nogem": "structure", "ruins_statue_mage": "structure",
    "ruins_statue_mage_nogem": "structure", "knight_nightmare_ruinsrespawner_inst": "marker",
    "ancient_altar": "landmark", "ancient_altar_broken": "landmark", "sacred_chest": "landmark",
    "atrium_statue": "structure", "atrium_statue_facing": "structure", "atrium_light": "structure",
    "atrium_rubble": "structure", "atrium_overgrowth": "landmark", "archive_chandelier": "structure",
    "archive_moon_statue": "structure", "archive_rune_statue": "structure", "archive_security_desk": "structure",
    "archive_security_waypoint": "marker", "archive_ambient_sfx": "marker", "archive_switch": "landmark",
    "archive_switch_base": "landmark", "archive_portal": "landmark", "archive_orchestrina_main": "landmark",
    "archive_orchestrina_small": "structure", "archive_lockbox_dispencer": "landmark", "archive_cookpot": "structure",
    "archive_centipede_husk": "structure", "archive_pillar": "marker",
    "vault_teleporter": "structure", "vault_rune": "landmark", "vault_lobby_exit": "landmark",
    "vault_chandelier_broken": "structure", "vault_pillar": "marker",
    "grotto_pool_big": "structure", "grotto_pool_small": "structure", "grotto_waterfall_big": "structure",
    "grotto_waterfall_small1": "structure", "grotto_waterfall_small2": "structure",
    **{f"grotto_moonglass_{i}": "resource" for i in range(1, 5)},
    "daywalker_pillar": "landmark", "oceanwhirlbigportalexit": "cave_entrance", "rabbitkinghorn_container": "landmark",
    "tree_rock1": "resource", "tree_rock2": "resource", "cave_banana_tree": "resource",
    "toadstool_cap": "boss", "skeleton_notplayer_1": "structure", "skeleton_notplayer_2": "structure",
    # dropped items lying in the caves
    "orangegem": "item", "yellowgem": "item", "greengem": "item", "purplegem": "item", "redgem": "item",
    "bluegem": "item", "strawhat": "item", "mask_ancient_masonhat": "item", "mask_ancient_handmaidhat": "item",
    "mask_ancient_architecthat": "item", "vaultrelic_vase": "item", "vaultrelic_planter": "item", "vaultrelic_bowl": "item",
    # hidden helpers
    "gelblobspawningground": "marker", "cave_vent_mite_spawner": "marker", "mushgnome_spawner": "marker",
    "rockyherd": "marker", "atrium_fence": "marker", "cavelight": "marker", "cavelight_small": "marker",
    "cavelight_tiny": "marker", "cavelight_atrium": "marker", "cavelightmoon": "marker",
    "cavelightmoon_small": "marker", "cavelightmoon_tiny": "marker", "vault_ground_pattern_fx": "marker",
    "vault_chandelier": "marker", "vault_chandelier_decor": "marker",
}
for _p in ("pillar_cave", "pillar_stalactite", "pillar_ruins", "pillar_algae", "pillar_cave_rock",
           "pillar_cave_flintless", "pillar_atrium", "moonglass_stalactite1", "moonglass_stalactite2",
           "moonglass_stalactite3"):
    CAVE_EXPLICIT[_p] = "marker"
EXPLICIT.update(CAVE_EXPLICIT)
# items take their own category (a respawner of a structure stays a hidden marker unless listed above)

CAVE_NAMES = {
    "cave_exit": "Stairs (Cave Exit)", "oceanwhirlbigportalexit": "Ocean Detritus (Great Whirlpool exit)",
    "lightflier_flower": "Bulbous Lightbug plant", "cave_hole": "Cave Hole",
    **{k: f"Relic ({v})" for k, v in _RELIC.items()},
    "ruins_rubble_chair": "Broken Relic (chair)", "ruins_rubble_table": "Broken Relic (table)",
    "ruins_rubble_vase": "Broken Relic (vase)", "brokenwall_ruins": "Broken Thulecite Wall",
    "fissure": "Nightmare Fissure", "fissure_lower": "Nightmare Fissure (lower)",
    "ruins_statue_head": "Ancient Statue (head, gem)", "ruins_statue_head_nogem": "Ancient Statue (head)",
    "ruins_statue_mage": "Ancient Statue (mage, gem)", "ruins_statue_mage_nogem": "Ancient Statue (mage)",
    "tree_rock1": "Boulderbough", "tree_rock2": "Boulderbough",
    "stalagmite_low": "Stalagmite (low)", "stalagmite_med": "Stalagmite (medium)",
    "stalagmite_tall_low": "Stalagmite (tall, low)", "stalagmite_tall_med": "Stalagmite (tall, medium)",
    "stalagmite_tall_full": "Stalagmite (tall, full)",
    "flower_cave_double": "Light Flower (double)", "flower_cave_triple": "Light Flower (triple)",
    "flower_cave_double_withered": "Withered Light Flower (double)",
    "flower_cave_triple_withered": "Withered Light Flower (triple)",
    "archive_chandelier": "Archive Chandelier", "archive_security_waypoint": "Sentrypede patrol waypoint",
    "archive_ambient_sfx": "Archive ambience emitter", "archive_pillar": "Archive pillar",
    "archive_orchestrina_small": "Ancient Orchestrina (small)",
    "dropperweb": "Dangling Depth Dweller web", "gelblobspawningground": "Icker spawning ground",
    "cave_vent_mite_spawner": "Geothermite spawner", "mushgnome_spawner": "Mush Gnome spawner",
    "daywalkerspawningground": "Nightmare Werepig spawning ground", "rockyherd": "Rock Lobster herd centre",
    "shadowthrall_centipede_spawner": "Mega Blight spawner", "rocky_boss": "Rock Master",
    "grotto_moonglass_1": "Moon Glass formation (Lunar Grotto)", "grotto_moonglass_2": "Moon Glass formation (Lunar Grotto)",
    "grotto_moonglass_3": "Moon Glass formation (Lunar Grotto)", "grotto_moonglass_4": "Moon Glass formation (Lunar Grotto)",
    "grotto_waterfall_big": "Grotto Waterfall", "grotto_waterfall_small1": "Grotto Waterfall (small)",
    "grotto_waterfall_small2": "Grotto Waterfall (small)",
    "moonglass_stalactite1": "Moon Glass stalactite", "moonglass_stalactite2": "Moon Glass stalactite",
    "moonglass_stalactite3": "Moon Glass stalactite",
    "pillar_cave": "Cave pillar", "pillar_stalactite": "Stalactite pillar", "pillar_ruins": "Ruins pillar",
    "pillar_algae": "Algae pillar", "pillar_cave_rock": "Cave rock pillar", "pillar_cave_flintless": "Cave pillar",
    "pillar_atrium": "Atrium pillar", "atrium_fence": "Atrium fence", "cavelight": "Sinkhole light beam",
    "cavelight_small": "Sinkhole light beam (small)", "cavelight_tiny": "Sinkhole light beam (tiny)",
    "cavelight_atrium": "Atrium light beam", "cavelightmoon": "Lunar Grotto light beam",
    "cavelightmoon_small": "Lunar Grotto light beam (small)", "cavelightmoon_tiny": "Lunar Grotto light beam (tiny)",
    "vault_pillar": "Sanctum pillar", "vault_chandelier": "Sanctum chandelier", "vault_chandelier_decor": "Sanctum chandelier",
    "vault_ground_pattern_fx": "Sanctum floor pattern", "atriummarker_gate_center": "Atrium gate centre",
    "skeleton_notplayer_1": "Skeleton", "skeleton_notplayer_2": "Skeleton", "ruins_chair_shadeling": "Resting Horror",
    "vaultmarker_lobby_to_archive": "Sanctum lobby → Archive marker",
}
NAME_OVERRIDES.update(CAVE_NAMES)

CAVE_ALIASES = {
    "cave_exit": ["stairs", "cave exit", "exit", "surface", "ladder", "way up"],
    "oceanwhirlbigportalexit": ["whirlpool", "great whirlpool", "ocean detritus", "whirlpool exit"],
    "minotaur": ["ancient guardian", "minotaur", "guardian", "rhino"],
    "minotaur_ruinsrespawner_inst": ["ancient guardian", "minotaur", "guardian"],
    "atrium_gate": ["ancient gateway", "fuelweaver", "ancient fuelweaver", "atrium", "stalker", "gateway"],
    "toadstool_cap": ["toadstool", "toad stool", "misery toadstool", "toad"],
    "daywalker": ["nightmare werepig", "werepig", "daywalker"],
    "daywalkerspawningground": ["nightmare werepig", "werepig", "daywalker"],
    "rocky_boss": ["rock master", "rock lobster boss", "rocky boss"],
    "ancient_altar": ["ancient pseudoscience station", "pseudoscience", "ancient station", "thulecite crafting", "altar"],
    "ancient_altar_broken": ["broken ancient pseudoscience station", "pseudoscience", "broken altar", "altar"],
    "sacred_chest": ["ancient chest", "sacred chest", "ruins chest"],
    "pandoraschest": ["ornate chest", "ruins chest", "chest", "loot"],
    "archive_switch": ["ornate pedestal", "archive pedestal", "gem pedestal", "archive puzzle"],
    "archive_orchestrina_main": ["orchestrina", "archive puzzle", "ancient orchestrina"],
    "archive_lockbox_dispencer": ["fountain of knowledge", "distilled knowledge", "archive"],
    "archive_portal": ["sealed portal", "archive portal"],
    "archive_cookpot": ["ancient kiln", "archive cookpot", "kiln"],
    "archive_centipede_husk": ["sentrypede", "centipede", "archive centipede"],
    "dustmothden": ["dust moth", "dustmoth", "tidy hidey hole", "dust moth den"],
    "mushtree_tall": ["blue mushtree", "mushroom tree", "mushtree", "tree"],
    "mushtree_medium": ["red mushtree", "mushroom tree", "mushtree", "tree"],
    "mushtree_small": ["green mushtree", "mushroom tree", "mushtree", "tree"],
    "mushtree_moon": ["lunar mushtree", "moon mushtree", "mushroom tree", "mushtree", "tree"],
    "cave_banana_tree": ["banana", "cave banana", "banana tree"],
    "flower_cave": ["light flower", "light bulb", "lightbulb"], "flower_cave_double": ["light flower", "light bulb"],
    "flower_cave_triple": ["light flower", "light bulb"],
    "lightflier_flower": ["bulbous lightbug", "lightbug", "lightflier", "glowing plant"],
    "lightflier": ["bulbous lightbug", "lightbug", "lightflier"],
    "wormlight_plant": ["mysterious plant", "glow berry", "worm light", "depths worm lure"],
    "worm": ["depths worm", "worm", "cave worm"],
    "slurtlehole": ["slurtle mound", "slurtle", "snurtle", "slurtle hole"],
    "batcave": ["bat cave", "batilisk", "bat"], "batbosscave": ["big bat cave", "batilisk", "bat cave"],
    "spiderhole": ["spilagmite", "spider hole", "cave spider", "spitter"],
    "dropperweb": ["dangling depth dweller", "dropper", "white spider", "cave spider web"],
    "monkeybarrel": ["splumonkey pod", "monkey barrel", "monkey", "splumonkey"],
    "rabbithouse": ["rabbit hutch", "bunnyman house", "bunny man", "bunnyman hutch"],
    "tentacle_pillar": ["big tentacle", "tentacle pillar", "tentapillar"],
    "nightmarelight": ["nightmare light", "nightmare lamp"],
    "fissure": ["nightmare fissure", "fissure", "nightmare fuel"], "fissure_lower": ["nightmare fissure", "fissure"],
    "wall_ruins": ["thulecite wall", "ruins wall"], "brokenwall_ruins": ["broken thulecite wall", "thulecite wall", "ruins wall"],
    "thulecite": ["thulecite"], "thulecite_pieces": ["thulecite fragments", "thulecite"],
    "lichen": ["cave lichen", "lichen"], "cave_fern": ["fern", "ferns"],
    "stalagmite": ["stalagmite", "boulder", "rock"], "stalagmite_tall": ["stalagmite", "tall stalagmite", "boulder"],
    "tree_rock1": ["boulderbough", "rock tree"], "tree_rock2": ["boulderbough", "rock tree"],
    "cave_vent_rock": ["fumarole", "vent", "geothermite", "steam vent"],
    "grotto_pool_big": ["vitreoasis", "grotto pool", "moon glass pool"],
    "grotto_pool_small": ["small vitreoasis", "grotto pool"],
    **{f"grotto_moonglass_{i}": ["moon glass", "moonglass", "grotto"] for i in range(1, 5)},
    "atrium_light": ["ancient beacon", "atrium"], "atrium_statue": ["ancient statue", "atrium"],
    "atrium_overgrowth": ["ancient obelisk", "atrium"],
    "vault_teleporter": ["sanctum waymark", "vault teleporter", "sanctum"],
    "vault_rune": ["sanctum lunarune stone", "sanctum"], "vault_lobby_exit": ["chasm", "sanctum exit", "vault exit"],
    "chessjunk1": ["broken clockworks", "clockwork", "gears"], "chessjunk2": ["broken clockworks", "clockwork", "gears"],
    "chessjunk3": ["broken clockworks", "clockwork", "gears"],
    "knight_nightmare": ["damaged knight", "clockwork knight", "knight"],
    "rook_nightmare": ["damaged rook", "clockwork rook", "rook"],
    "bishop_nightmare": ["damaged bishop", "clockwork bishop", "bishop"],
    "cave_hole": ["cave hole", "hole", "pit"], "pond_cave": ["cave pond", "pond", "eel"],
    "guano": ["guano", "bat poop", "manure"], "slurper": ["slurper", "hat monster"],
}
for _k, _v in CAVE_ALIASES.items():
    ALIASES[_k] = list(dict.fromkeys(ALIASES.get(_k, []) + _v))
for _k in ("cave_entrance", "cave_entrance_open", "cave_entrance_ruins"):
    ALIASES[_k] = ALIASES[_k] + ["stairs", "cave link"]

# biomes from cave topology task names (stable across worlds)
CAVE_TASK_BIOME = [
    (r"^BlueForest", "Blue Mushtree Forest"), (r"^RedForest", "Red Mushtree Forest"),
    (r"^GreenForest", "Green Mushtree Forest"), (r"^RockyLand", "Rocky Plains"),
    (r"^BigBatCave", "Bat Cave"), (r"^CaveJungle", "Wilds"), (r"^CaveSwamp", "Cave Swamp"),
    (r"^Mud(World|Cave|Lights|Pit)", "Mud Caves"), (r"^(PleasantSinkhole|SwampySinkhole)", "Sinkhole"),
    (r"^(SpillagmiteCaverns|SpiderLand)", "Spillagmite Caverns"), (r"^RabbitSpiderWar", "Rabbit Town"),
    (r"^LichenLand", "Lichen Land (Ruins)"), (r"^TheLabyrinth", "Labyrinth (Ruins)"),
    (r"^Military", "Military (Ruins)"), (r"^(Sacred|SacredAltar|SacredDanger|MuddySacred)$", "Sacred Grounds (Ruins)"),
    (r"^Residential", "Village (Ruins)"), (r"^AtriumMaze", "Ancient Atrium"), (r"^ArchiveMaze", "Ancient Archive"),
    (r"^MoonCaveForest", "Lunar Grotto"), (r"^ToadStoolTask", "Toadstool Arena"), (r"^Vault", "Sanctum"),
    (r"^CentipedeCaveTask", "Fumarole Caverns"), (r"^START$", "Cave Start"),
]
CAVE_TILE_BIOME = {
    "CAVE": "Cave", "FUNGUS": "Blue Mushtree Forest", "FUNGUSRED": "Red Mushtree Forest",
    "FUNGUSGREEN": "Green Mushtree Forest", "FUNGUSMOON": "Lunar Grotto", "SINKHOLE": "Sinkhole",
    "UNDERROCK": "Rocky Plains", "MUD": "Mud Caves", "BRICK": "Ruins", "TILES": "Ruins", "TRIM": "Ruins",
    "ARCHIVE": "Ancient Archive", "VAULT": "Sanctum", "VENT": "Fumarole Caverns", "IMPASSABLE": "Cave Wall",
    "MARSH": "Cave Swamp", "ROCKY": "Rocky Plains", "DIRT": "Cave", "GRASS": "Sinkhole", "FOREST": "Sinkhole",
    "SAVANNA": "Sinkhole", "WOODFLOOR": "Set Piece (wood floor)",
}
for _b, _a in {
    "Blue Mushtree Forest": ["blue forest", "blue mushroom forest", "mushtree forest", "mushroom forest", "fungus"],
    "Red Mushtree Forest": ["red forest", "red mushroom forest", "mushtree forest", "mushroom forest"],
    "Green Mushtree Forest": ["green forest", "green mushroom forest", "mushtree forest", "mushroom forest"],
    "Rocky Plains": ["rocky plains", "rock lobster plains", "slurtle plains", "rocky"],
    "Bat Cave": ["bat cave", "batilisk cave", "guano"], "Wilds": ["wilds", "cave jungle", "banana", "jungle", "ruins"],
    "Cave Swamp": ["cave swamp", "swamp", "marsh", "tentacle"], "Mud Caves": ["mud", "mud biome", "light flower"],
    "Sinkhole": ["sinkhole", "sunlit", "cave grassland", "sinkhole forest"],
    "Spillagmite Caverns": ["spillagmite", "spilagmite", "spider caves", "cave spiders"],
    "Rabbit Town": ["rabbit town", "bunnyman town", "bunnymen", "rabbit spider war"],
    "Lichen Land (Ruins)": ["lichen", "lichen land", "ruins", "monkey"],
    "Labyrinth (Ruins)": ["labyrinth", "maze", "ruins", "ancient guardian"],
    "Military (Ruins)": ["military", "ruins", "clockworks"],
    "Sacred Grounds (Ruins)": ["sacred", "sacred grounds", "ruins", "ancient pseudoscience station", "altar"],
    "Village (Ruins)": ["village", "residential", "ruins", "relics"],
    "Ancient Atrium": ["atrium", "fuelweaver", "ancient gateway"],
    "Ancient Archive": ["archive", "archives", "ancient archives", "dust moth"],
    "Lunar Grotto": ["grotto", "lunar grotto", "moon grotto", "moon caves", "lunar mushtree"],
    "Toadstool Arena": ["toadstool", "toadstool arena", "toad"],
    "Sanctum": ["sanctum", "vault"], "Fumarole Caverns": ["fumarole", "vents", "vent", "geothermite", "mega blight"],
    "Cave Start": ["cave start", "caves start", "start"], "Cave Wall": ["wall", "cave wall", "impassable"],
    "Ruins": ["ruins", "ancient ruins", "thulecite"],
}.items():
    BIOME_ALIASES[_b] = _a

# rooms worth a named landmark in the caves
CAVE_ROOMS = {
    "Altar": "Ancient Pseudoscience Station (Sacred Altar)", "BrokenAltar": "Broken Altar room",
    "LabyrinthEntrance": "Labyrinth entrance", "MilitaryEntrance": "Military entrance",
    "RuinedCityEntrance": "Ruined City entrance", "ArchiveMazeEntrance": "Ancient Archive entrance",
    "AtriumMazeEntrance": "Ancient Atrium entrance", "Vault_Lobby": "Sanctum lobby", "Vault_Vault": "Sanctum vault",
    "ToadstoolArenaCave": "Toadstool arena", "ToadstoolArenaMud": "Toadstool arena", "RabbitTown": "Rabbit Town",
    "BattyCave": "Big Bat Cave", "CentipedeNest": "Mega Blight nest", "MoonMushForest_entrance": "Lunar Grotto entrance",
    "RuinedGuarden": "Ruined Guarden", "Barracks": "Barracks (Military)", "SacredBarracks": "Sacred barracks",
    "Spiral": "Spiral (Ruins)", "Bishops": "Bishops (Ruins)", "START": "Cave start",
}
CAVE_REGION_LANDMARKS = ["Labyrinth (Ruins)", "Military (Ruins)", "Sacred Grounds (Ruins)", "Village (Ruins)",
                         "Ancient Atrium", "Ancient Archive", "Lunar Grotto", "Toadstool Arena", "Sanctum",
                         "Bat Cave", "Rabbit Town", "Fumarole Caverns", "Wilds", "Lichen Land (Ruins)"]

BOSSES.extend([
    {"key": "daywalker_caves", "name": "Nightmare Werepig (caves)", "entities": ["daywalker"],
     "spawners": ["daywalkerspawningground"], "shard": "Caves",
     "note": "Chained between Cracked Pillars at one of the Nightmare Werepig spawning grounds in the caves."},
    {"key": "rocky_boss", "name": "Rock Master", "entities": ["rocky_boss"], "spawners": [], "shard": "Caves",
     "note": "Caves only."},
    {"key": "shadowthrall_centipede", "name": "Mega Blight", "entities": ["shadowthrall_centipede"],
     "spawners": ["shadowthrall_centipede_spawner"], "shard": "Caves", "note": "Caves only."},
])
for _b in BOSSES:
    if _b["key"] == "minotaur":
        _b["spawners"] = ["minotaur_ruinsrespawner_inst"]
    if _b["key"] in ("toadstool", "minotaur", "stalker"):
        _b["shard"] = "Caves"
    _b.setdefault("shard", "Master" if not _b["note"].startswith("Caves only") else "Caves")
for _b in BOSSES:
    if _b["key"] == "stalker":
        _b["entities"] = ["stalker_atrium", "stalker"]
    if _b["key"] == "daywalker":
        _b["name"] = "Scrappy Werepig"
        _b["entities"] = ["daywalker2"]
        _b["note"] = "Scrappy Werepig is found at the Junkyard on the surface."


def biome_for_cave_node(node_id: str, dominant_tile: str):
    task = node_id.split(":")[0]
    for pat, biome in CAVE_TASK_BIOME:
        if re.search(pat, task):
            return biome
    return CAVE_TILE_BIOME.get(dominant_tile) or (dominant_tile or "").title() or None


def derived_name(prefab: str, P: dict):
    """Name for an unnamed variant prefab from its base (stalagmite_tall_low -> Stalagmite)."""
    base = prefab
    for _ in range(4):
        base = re.sub(r"(_ruinsrespawner_inst|_low|_med|_full|_tall|_withered|_double|_triple|_nogem|_?\d+)$", "", base)
        info = P.get(base)
        if info and info.get("name"):
            return info["name"]
    return None

# map icons for prefabs whose own minimap icon is missing or misleading
ICONS = {
    "minotaur": "inv/minotaurhorn.png", "minotaur_ruinsrespawner_inst": "inv/minotaurhorn.png",
    "daywalker": "mm/daywalker_pillar.png", "daywalkerspawningground": "mm/daywalker_pillar.png",
    "daywalker_pillar": "mm/daywalker_pillar.png", "rocky_boss": "inv/atrium_ritual_organ_rocky.png",
    "shadowthrall_centipede_spawner": "inv/horrorfuel.png", "bunnyman": "inv/manrabbit_tail.png",
    "bishop_nightmare": "inv/gears.png", "knight_nightmare": "inv/gears.png", "rook_nightmare": "inv/gears.png",
    "rocky": "inv/atrium_ritual_organ_rocky.png", "worm": "inv/wormlight.png", "spiderhole": "mm/cavespider_den.png",
    "dropperweb": "inv/spider_dropper.png", "icehound": "inv/houndstooth.png", "tentacle": "inv/tentaclespike.png",
    "ruins_chair": "inv/ruinsrelic_chair.png", "ruins_table": "inv/ruinsrelic_table.png",
    "ruins_vase": "inv/ruinsrelic_vase.png", "ruins_plate": "inv/ruinsrelic_plate.png",
    "ruins_bowl": "inv/ruinsrelic_bowl.png", "ruins_chipbowl": "inv/ruinsrelic_chipbowl.png",
    "ruins_rubble_chair": "mm/relic.png", "ruins_rubble_table": "mm/relic.png", "ruins_rubble_vase": "mm/relic.png",
    "brokenwall_ruins": "inv/thulecite_pieces.png", "wall_ruins": "inv/thulecite.png", "wall_ruins_2": "inv/thulecite.png",
    "fissure": "inv/nightmarefuel.png", "fissure_lower": "inv/nightmarefuel.png", "nightmarelight": "mm/nightmarelight.png",
    "ruins_statue_head": "mm/statue_ruins.png", "ruins_statue_head_nogem": "mm/statue_ruins.png",
    "ruins_statue_mage": "mm/statue_ruins.png", "ruins_statue_mage_nogem": "mm/statue_ruins.png",
    "tree_rock1": "mm/tree_rock.png", "tree_rock2": "mm/tree_rock.png", "stalagmite_low": "mm/stalagmite.png",
    "stalagmite_med": "mm/stalagmite.png", "stalagmite_tall_low": "mm/stalagmite_tall.png",
    "stalagmite_tall_med": "mm/stalagmite_tall.png", "stalagmite_tall_full": "mm/stalagmite_tall.png",
    "flower_cave": "mm/bulb_plant.png", "flower_cave_double": "mm/bulb_plant.png", "flower_cave_triple": "mm/bulb_plant.png",
    "flower_cave_withered": "mm/bulb_plant_withered.png", "flower_cave_double_withered": "mm/bulb_plant_withered.png",
    "flower_cave_triple_withered": "mm/bulb_plant_withered.png", "lightflier_flower": "inv/lightbulb.png",
    "lightflier": "inv/wormwood_mutantproxy_lightflier.png", "wormlight_plant": "inv/wormlight.png",
    "cave_fern": "inv/foliage.png", "cave_fern_withered": "inv/foliage.png",
    "mushtree_tall": "mm/mushroom_tree.png", "mushtree_medium": "mm/mushroom_tree_med.png",
    "mushtree_small": "mm/mushroom_tree_small.png", "chessjunk1": "mm/chessjunk.png", "chessjunk2": "mm/chessjunk.png",
    "chessjunk3": "mm/chessjunk.png", "archive_moon_statue": "mm/archive_moon_statue1.png",
    "archive_rune_statue": "mm/archive_runes.png", "archive_switch": "mm/archive_power_switch.png",
    "archive_switch_base": "mm/archive_power_switch.png", "archive_lockbox_dispencer": "mm/archive_knowledge_dispensary.png",
    "archive_cookpot": "mm/cookpot_archive.png", "archive_centipede_husk": "inv/archive_resonator_item.png",
    "archive_chandelier": "mm/pillar_archive.png", "atrium_statue_facing": "mm/atrium_statue.png",
    "grotto_moonglass_1": "inv/moonglass.png", "grotto_moonglass_2": "inv/moonglass.png",
    "grotto_moonglass_3": "inv/moonglass.png", "grotto_moonglass_4": "inv/moonglass.png",
    "grotto_waterfall_big": "mm/grotto_pool_big.png", "grotto_waterfall_small1": "mm/grotto_pool_small.png",
    "grotto_waterfall_small2": "mm/grotto_pool_small.png", "sanityrock": "mm/obelisk.png", "insanityrock": "mm/obelisk.png",
    "cave_exit": "mm/cave_open2.png", "vault_chandelier_broken": "mm/vault_rune.png",
    "skeleton_notplayer_1": "inv/boneshard.png", "skeleton_notplayer_2": "inv/boneshard.png",
}
