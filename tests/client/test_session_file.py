"""Round 77: ap_in.txt deleted while the client is connected is written again, whole."""

import asyncio
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import paths  # noqa: E402

AP = str(paths.APTEST)
paths.install_world()
sys.path.insert(0, AP)
os.chdir(AP)

from NetUtils import NetworkItem  # noqa: E402
from worlds.ff_resonance.client import FFResonanceContext  # noqa: E402

POTION, POTION_X2 = 1001, 1002
SESSION_KEY = "S77:0:1"
SLOT_DATA = {"open_world": True, "starting_party": [1004, 1005]}


async def main():
    folder = tempfile.mkdtemp()
    os.makedirs(os.path.join(folder, "Scripts"))
    open(os.path.join(folder, "Scripts", "main.lua"), "w").close()
    ctx = FFResonanceContext(None, None, folder)

    async def fake_send(msgs):
        pass

    ctx.send_msgs = fake_send
    ctx.session_key, ctx.slot, ctx.team = SESSION_KEY, 1, 0
    ctx.player_names = {1: "Jones"}
    ctx.server_address = "wss://archipelago.gg:38281"
    ctx.slot_data = SLOT_DATA
    ctx.start_session()
    ctx.write_config(SLOT_DATA)
    ctx.items_received = [NetworkItem(POTION, 1, 1, 0), NetworkItem(POTION_X2, 2, 1, 0)]
    ctx.write_new_items()
    in_path = os.path.join(folder, "ap_in.txt")
    assert ctx.restore_session_file() is False, "the file is there: nothing to do"

    os.remove(in_path)
    assert ctx.restore_session_file() is True
    ctx.write_new_items()
    lines = open(in_path, encoding="utf-8").read().splitlines()
    assert lines[0] == f"seed\t{SESSION_KEY}", lines[0]
    assert "cfg\topenworld\t1" in lines and "cfg\tparty\t1004,1005" in lines, lines
    assert "cfg\tforge\t0" in lines, "round 105: a seed without the option has no forge locations"
    assert "cfg\tkeyitems\t1" in lines, "round 107: key items are shuffled by default, also in old seeds"
    assert "cfg\tadamantite\t0" in lines, "round 133: an older seed keeps its Adamantite chests vanilla"
    assert "cfg\tchloe\t0" in lines, "round 218: Chloe's check is not in this seed's locations"
    assert "cfg\tumbra\t0" in lines, "round 219: nor is Umbra's"
    assert "cfg\tarena\t0" in lines, "round 135: a seed without the option has no Arena locations"
    assert "cfg\tarms\t0" in lines, "round 135: nor Chamber of Arms locations"
    assert "cfg\tespers\t0" in lines and "cfg\tships\t0" in lines, "round 136: nor espers or merchant ships"
    assert "cfg\tpartymembers\t1" in lines and "cfg\tvisions\t1" in lines, \
        "round 131: the shuffles for the welcome window, on in a seed without the options"
    assert "server\tarchipelago.gg:38281" in lines and "player\tJones" in lines, \
        "round 128: the save cards name the server (no wss://) and the slot"
    items = [line.split("\t")[1] for line in lines if line.startswith("item\t")]
    assert items == ["0", "1"], "every item again, from index 0: " + str(items)

    assert not any(l.startswith("cfg\tmusic\t") for l in lines), "round 193: no music line without the option"
    for music, mode in ((True, "track"), ("per_track", "track"), ("every_area", "area")):
        os.remove(in_path)
        ctx.slot_data = {"open_world": True, "music_shuffle": music, "music_seed": 4242}
        ctx.start_session()
        ctx.write_config(ctx.slot_data)
        music_lines = open(in_path, encoding="utf-8").read().splitlines()
        assert "cfg\tmusic\t4242" in music_lines, "round 193: the music seed"
        assert f"cfg\tmusic_mode\t{mode}" in music_lines, "round 195: the mode; a round 193 seed's True is per_track"
    os.remove(in_path)
    ctx.slot_data = {"open_world": True, "music_shuffle": "off", "music_seed": 0}
    ctx.start_session()
    ctx.write_config(ctx.slot_data)
    assert not any(l.startswith("cfg\tmusic") for l in open(in_path, encoding="utf-8").read().splitlines())

    # Round 155: espers and shuffle_summons map to cfg espers / cfg esperitems, and no questbosses
    for shuffle_summons in (1, 0):
        os.remove(in_path)
        ctx.slot_data = {"open_world": True, "starting_party": [1004, 1005], "espers": True, "shuffle_summons": shuffle_summons}
        ctx.start_session()
        ctx.write_config(ctx.slot_data)
        new_lines = open(in_path, encoding="utf-8").read().splitlines()
        assert "cfg\tespers\t1" in new_lines, new_lines
        assert f"cfg\tesperitems\t{shuffle_summons}" in new_lines, new_lines
        assert not any(l.startswith("cfg\tquestbosses\t") for l in new_lines), new_lines
    assert "cfg\trestock\t1" in lines and not any(l.startswith("cfg\tshopprices\t") for l in lines), \
        "round 163: an older seed restocks at the slots' own prices"
    assert not any(l.startswith("cfg\tstartgil\t") for l in lines), "round 165: an older seed keeps the game's gil"

    # Round 226: Librasanity, who has Libra, and enemies scanned from the start
    os.remove(in_path)
    ctx.slot_data = {"open_world": True, "starting_party": [1004, 1005], "librasanity": 1, "librasanity_libra": 1,
                     "enemies_scanned": False}
    ctx.start_session()
    ctx.write_config(ctx.slot_data)
    new_lines = open(in_path, encoding="utf-8").read().splitlines()
    assert {"cfg\tlibrasanity\t1", "cfg\tlibra\t1", "cfg\tscanned\t0"} <= set(new_lines), new_lines
    assert "cfg\tlibrasanity\t0" in lines and "cfg\tscanned\t0" in lines, "an older seed has neither"

    # Round 163: the seed's restock switch and its prices, shop:item=gil
    os.remove(in_path)
    ctx.slot_data = {"open_world": True, "starting_party": [1004, 1005], "shopsanity": True, "restock_shop": False,
                     "shop_prices": {"shop:25:14": 1200, "shop:2:10805": 90}, "starting_gil": 5000}
    ctx.start_session()
    ctx.write_config(ctx.slot_data)
    new_lines = open(in_path, encoding="utf-8").read().splitlines()
    assert "cfg\tstartgil\t5000" in new_lines, new_lines
    assert "cfg\trestock\t0" in new_lines and "cfg\tshopprices\t25:14=1200,2:10805=90" in new_lines, new_lines

    # Round 189 (idea 28): shuffled party skills, its cutoff and progressive items; an older seed has none
    assert "cfg\tskills\t0" in lines, "an older seed shuffles no skills"
    os.remove(in_path)
    ctx.slot_data = {"open_world": True, "starting_party": [1004, 1005], "shuffle_party_skills": 1,
                     "party_skill_level_cutoff": 40, "party_skill_items": 1}
    ctx.start_session()
    ctx.write_config(ctx.slot_data)
    new_lines = open(in_path, encoding="utf-8").read().splitlines()
    assert {"cfg\tskills\t1", "cfg\tskillcutoff\t40", "cfg\tskillitems\t1"} <= set(new_lines), new_lines
    assert not any(line.startswith("cfg\tskilldeal") for line in new_lines), "vanilla deals nothing"
    # Round 191 (chaos): the deal, as unit:slot skill=dealt skill
    os.remove(in_path)
    ctx.slot_data = {"open_world": True, "starting_party": [1004, 1005], "shuffle_party_skills": 2,
                     "party_skill_level_cutoff": 40, "party_skill_items": 0,
                     "party_skill_deal": {"skill:1001:401080": 403090, "skill:1003:403090": 401080}}
    ctx.start_session()
    ctx.write_config(ctx.slot_data)
    new_lines = open(in_path, encoding="utf-8").read().splitlines()
    assert "cfg\tskills\t2" in new_lines and "cfg\tskilldeal\t1001:401080=403090,1003:403090=401080" in new_lines, new_lines
    assert "cfg\tawaken\t0" in new_lines, "round 198: no awakening shuffle on an older seed"
    assert "cfg\tranks\t0" in new_lines, "round 206: no Mastery Rank shuffle on an older seed"
    # Round 198 (idea 28): Vision awakening shuffled
    os.remove(in_path)
    ctx.slot_data = {"open_world": True, "starting_party": [1004, 1005], "shuffle_vision_awakening": 1}
    ctx.start_session()
    ctx.write_config(ctx.slot_data)
    new_lines = open(in_path, encoding="utf-8").read().splitlines()
    assert "cfg\tawaken\t1" in new_lines, new_lines
    # Round 201 (chaos): each Vision's dealt skills, levels split by "/", slots by "."; JSON keys are strings
    os.remove(in_path)
    ctx.slot_data = {"open_world": True, "starting_party": [1004, 1005], "shuffle_vision_awakening": 2,
                     "vision_skill_deal": {"13024": [[220010], [], [220020, 1443], [1250]],
                                           "13017": [[220210, 1275], [414200], [220030], [220230]]}}
    ctx.start_session()
    ctx.write_config(ctx.slot_data)
    new_lines = open(in_path, encoding="utf-8").read().splitlines()
    assert "cfg\tawaken\t2" in new_lines, new_lines
    assert ("cfg\tawakendeal\t13017=220210.1275/414200/220030/220230,13024=220010//220020.1443/1250"
            in new_lines), new_lines
    # Round 206 (idea 28): Mastery Ranks, each member's own, up to rank 7
    os.remove(in_path)
    ctx.slot_data = {"open_world": True, "starting_party": [1004, 1005], "shuffle_mastery_ranks": 1,
                     "mastery_rank_checks": 1, "mastery_rank_cutoff": 7}
    ctx.start_session()
    ctx.write_config(ctx.slot_data)
    new_lines = open(in_path, encoding="utf-8").read().splitlines()
    assert {"cfg\tranks\t1", "cfg\trankeach\t1", "cfg\trankcutoff\t7"} <= set(new_lines), new_lines
    assert not any(line.startswith("cfg\trankdeal") for line in new_lines), "vanilla: no deal"
    # Round 211 (chaos): each Vision's dealt rank skills; JSON keys are strings
    os.remove(in_path)
    ctx.slot_data = {"open_world": True, "starting_party": [1004, 1005], "shuffle_mastery_ranks": 2,
                     "mastery_rank_deal": {"13062": {"3": 1326, "1": 400450}, "13017": {"1": 400640}}}
    ctx.start_session()
    ctx.write_config(ctx.slot_data)
    new_lines = open(in_path, encoding="utf-8").read().splitlines()
    assert {"cfg\tranks\t2", "cfg\trankdeal\t13017=1:400640,13062=1:400450.3:1326"} <= set(new_lines), new_lines
    print("ok  ap_in.txt written again after a delete")


asyncio.run(main())
