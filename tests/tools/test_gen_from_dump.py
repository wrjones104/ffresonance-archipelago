"""tools/gen_from_dump.py against a small fake dump.

The fake dump has the same shapes as tools/dump_game's output: DataTable JSON with
FText names, a CompositeDataTable of chest tables, map actors and class defaults.
"""

import csv
import importlib.util
import io
import json
import os
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("gen_from_dump", REPO / "tools" / "gen_from_dump.py")
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)

T = "tables/FFRS/Content/Datatable"
QUEST_COUNTER = 28      # Rear Support, Ahoy!
QUEST_FIGHT = 9001
IPOOH = 55             # Arise, Mechabo!'s hunt (board quest 1001)
IPOOH_GROUP = 2010
# Round 133: event fights. A thug (Enemy) in the quest's fight, Guardian (Boss) in a group no talk
# row starts, and a Sandworm (Boss) in a random battle, which is no event fight.
THUG, GUARDIAN, SANDWORM = 300, 406, 431
GUARDIAN_GROUP = 9904
ARMOR_COUNTER, ARMOR_LIST, ACCESSORY_LIST = 10015, 4018, 6011   # Olderion's armour and accessory counter


def ftext(en, ja="名前"):
    return {"TableId": "/Game/x", "Key": "k", "SourceString": ja, "LocalizedString": en}


def item(id_, en, type_="Consumables", **extra):
    return {"ID": id_, "Name": ftext(en), "ItemType": f"eItemType::{type_}", "buyingPrice": 10,
            "sellingPrice": 5, "isAvailableSale": True, **extra}


def write(root, rel, data):
    path = Path(root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def ref(name):
    return {"ObjectName": f"DataTable'{name}'", "ObjectPath": f"/Game/Datatable/Map/Gimmick/TreasureBox/{name}.0"}


def land_area(texture, wx, wy, bx, by, prio, cam, debug_only=False):
    """One area of DA_MapLandCapture, as dump_game's assets command writes it."""
    path = f"/Game/{texture}.{texture.rsplit('/', 1)[-1]}"
    entries = [] if debug_only else [{"Key": "eLandTexturePackageType::Shipping",
                                      "Value": {"AssetPathName": path, "SubPathString": ""}}]
    entries.append({"Key": "eLandTexturePackageType::Development",
                    "Value": {"AssetPathName": path.replace("/Game/UI/", "/Game/Debug/UI/"), "SubPathString": ""}})
    return {"LandTextureMap": entries, "WorldLocation": {"X": wx, "Y": wy}, "BoxSize": {"X": bx, "Y": by},
            "AreaBoxSet": {"Boxes": []}, "BasePriolity": prio, "CaptureCameraHeight": cam}


def make_dump(root):
    write(root, "manifest.json", {"failures": []})
    # Idea 47 (PR #3 review): the map pictures' places, for the PopTracker pins.
    write(root, "assets/FFRS/Content/Datatable/Map/Land/DA_MapLandCapture.json", [{
        "Type": "CPP_DA_MapLandCapture", "Name": "DA_MapLandCapture", "Properties": {"MapLandCaptureDataMap": [
            {"Key": "2000", "Value": {"LandWholeSize": {"X": 53550.0, "Y": 11000.0}, "AreaLandCaptureDataMap": [
                {"Key": "2", "Value": land_area("UI/Textures/MapCapture/Town_01Gra_20/Town_01Gra_20_2",
                                                13900.0, 1100.0, 1800.0, 1300.0, 1, 900.0)},
                {"Key": "1", "Value": land_area("UI/Textures/MapCapture/Town_01Gra_20/Town_01Gra_20_1",
                                                3800.0, -575.0, 5600.0, 6450.0, 0, 3225.0)},
            ]}},
            {"Key": "1000", "Value": {"AreaLandCaptureDataMap": [
                {"Key": "1", "Value": land_area("UI/Textures/MapCapture/Wld/Wld_1",
                                                20200.0, -15100.0, 7000.0, 9000.0, 18, 4500.0, debug_only=True)},
            ]}},
        ]}}])
    write(root, f"{T}/Item/DT_ConsumablesItemData.json", {"Rows": {
        "potion": item(1, "Potion"),
        "ether": item(3, "Ether　"),                       # a stray ideographic space
    }})
    write(root, f"{T}/Item/DT_SeedItemData.json", {"Rows": {
        "seed": item(9500, "<MISSING STRING TABLE ENTRY>"),    # falls back to the Japanese text
    }})
    write(root, f"{T}/Item/DT_EquipmentItemData.json", {"Rows": {
        "sword": item(10100, "Broadsword", "Equipment", EquipmentType="eEquipmentType::Weapon",
                      equipmentDetailType="eEquipmentDetailType::Sword", equipmentLimitSex="eUnitSex::None",
                      passiveList=[-1, -1]),
        "gloves": item(12034, "Insulated Gloves", "Equipment", EquipmentType="eEquipmentType::Accessory",
                       equipmentDetailType="eEquipmentDetailType::None", equipmentLimitSex="eUnitSex::None",
                       passiveList=[1250, -1]),
    }})
    # Round 73: what skills and gear do in a boss fight. Fina learns Cure at level 3, the Amelia
    # Vision has Stone from the start, and Insulated Gloves resist Lightning for anyone.
    # Round 189: Holy Ray is Fina's Limit Burst (command 10); the story's three skills and a Mechabo
    # quest's are there too, as in the game.
    plain = lambda skill_id, name, commands: {"ID": skill_id, "Name": ftext(name), "belongCommandList": commands,
                                              "defaultTargetRelation": "eRelation::Enemies", "TargetType": "eSkillTargetType::Single",
                                              "DamageType": "eSkillDamageType::None", "element": "eElement::None",
                                              "skillEffectType": "eSkillEffectType::None",
                                              "damageCalcType": "eSkillDamageCalcType::None", "effectBundleList": []}
    write(root, f"{T}/Skill/DT_SkillData.json", {"Rows": {
        "holyray": plain(403040, "Holy Ray", [10]),
        "holy": plain(210190, "Holy", [1]), "airstrike": plain(404030, "Enterprise Airstrike", [10]),
        "within": plain(401130, "The Power Within", [1]), "tackle": plain(404110, "Mechabo Tackle", [1]),
        "cure": {"ID": 210010, "Name": ftext("Cure"), "belongCommandList": [1], "defaultTargetRelation": "eRelation::Friendlies",
                 "TargetType": "eSkillTargetType::Single", "DamageType": "eSkillDamageType::Magic",
                 "element": "eElement::None", "skillEffectType": "eSkillEffectType::DamageAndRecovery",
                 "damageCalcType": "eSkillDamageCalcType::Magic", "effectBundleList": []},
        "stone": {"ID": 220210, "Name": ftext("Stone"), "belongCommandList": [1], "defaultTargetRelation": "eRelation::Enemies",
                  "TargetType": "eSkillTargetType::Single", "DamageType": "eSkillDamageType::Magic",
                  "element": "eElement::Earth", "skillEffectType": "eSkillEffectType::DamageAndRecovery",
                  "damageCalcType": "eSkillDamageCalcType::Magic", "effectBundleList": []},
    }})
    write(root, f"{T}/Skill/DT_PassiveSkillData.json", {"Rows": {
        "resist": {"ID": 1250, "Name": ftext("Resist Lightning"), "effectBundleList": [{"effectId": 5001}]},
    }})
    write(root, f"{T}/Skill/DT_SkillEffectData.json", {"Rows": {
        "resist": {"ID": 5001, "EffectType": "eSkillEffectType::AddElementResistance", "ParamList": [5, 2, -1]},
    }})
    write(root, f"{T}/Unit/DT_PlayableUnitParameter.json", {"Rows": {
        "fina": {"ID": 1003, "equipableWeaponType": "eEquipmentDetailType::Rod", "equipableArmorTypeList": []},
        "lid": {"ID": 1004, "equipableWeaponType": "eEquipmentDetailType::Gun", "equipableArmorTypeList": []},
    }})
    write(root, f"{T}/Unit/LevelParameter/Playable/DT_UnitLevelParameterFina.json", {"Rows": {
        "1": {"Level": 1, "AddSkills": [403040, -1]}, "3": {"Level": 3, "AddSkills": [210010, -1]},
    }})
    write(root, f"{T}/Event/TalkEvent/SubEvent/DT_TalkEventData_SubEv_Chapter02.json", {"Rows": {
        "C02_MechaboLvUp_03": {"AbilitySettings": {"UnitSettings": [{"UnitId": 1004, "AddAbilities": [404110]}]}},
        "C02_Other": {"AbilitySettings": {"UnitSettings": [{"UnitId": 1004, "AddAbilities": [404120]}]}},
    }})
    # Round 197 (idea 28): Amelia's awakening 1 has a passive after an empty slot.
    write(root, f"{T}/Item/Vision/DT_VisionAwakeningMasteryData.json", {"Rows": {
        "amelia0": {"ID": 13017, "Level": 0, "masteryPoint": 0, "detailData": [
            {"parameterType": "eVisionMasteryParameterType::ActiveSkill", "params": [220210, -1]},
            {"parameterType": "eVisionMasteryParameterType::None", "params": [-1, -1]}]},
        "amelia1": {"ID": 13017, "Level": 1, "masteryPoint": 1, "detailData": [
            {"parameterType": "eVisionMasteryParameterType::None", "params": [-1, -1]},
            {"parameterType": "eVisionMasteryParameterType::PassiveSkill", "params": [1250, -1]}]},
    }})
    # Round 206 (idea 28): a rank with a skill, a stat rank, and rank 9 with a stat and a Master Skill too.
    write(root, f"{T}/Item/Vision/DT_VisionSynchroMasteryData.json", {"Rows": {
        "amelia9": {"ID": 13017, "Level": 9, "masteryPoint": 4195, "detailData": [
            {"parameterType": "eVisionMasteryParameterType::ActiveSkill", "params": [220210, -1]},
            {"parameterType": "eVisionMasteryParameterType::BaseParameter", "params": [11, 8]},
            {"parameterType": "eVisionMasteryParameterType::MasterSkill", "params": [1301700, -1]}]},
        "amelia1": {"ID": 13017, "Level": 1, "masteryPoint": 10, "detailData": [
            {"parameterType": "eVisionMasteryParameterType::PassiveSkill", "params": [1250, -1]}]},
        "amelia2": {"ID": 13017, "Level": 2, "masteryPoint": 35, "detailData": [
            {"parameterType": "eVisionMasteryParameterType::BaseParameter", "params": [9, 5]}]},
    }})
    write(root, f"{T}/Item/Vision/DT_VisionItemData.json", {"Rows": {"cloud": item(13110, "Cloud", "Equipment"),
                                                                     "amelia": item(13017, "Amelia", "Equipment")}})
    write(root, f"{T}/Item/DT_ValuableItemData.json", {"Rows": {"jade": item(20005, "White Jade Stone", "Valuable")}})
    write(root, f"{T}/Item/DT_ArtifactItemData.json", {"Rows": {}})
    write(root, f"{T}/Event/Data/CollectMedal/DT_TalkEvent_CollectMedal.json", {"Rows": {
        "01_02": {"Num": 6, "Condition": "{progress:43}==11", "Text": ftext("1-Star Chamber"), "TreasureBoxItemId": 1},
        "01_01": {"Num": 3, "Condition": "{progress:43}==10", "Text": ftext("1-Star Chamber"), "TreasureBoxItemId": 0},
    }})
    write(root, f"{T}/Unit/DT_UnitParameter.json", {"Rows": {
        "rain": {"ID": 1001, "Name": ftext("Rain"), "Category": "eUnitCategory::Playable", "Race": "eRace::Human", "Level": 1},
        "ifrit": {"ID": 10452, "Name": ftext("Ifrit"), "Category": "eUnitCategory::Beast", "Race": "eRace::Beast", "Level": 1},
        "thug": {"ID": THUG, "Name": ftext("Thug"), "Category": "eUnitCategory::Enemy", "Race": "eRace::Human", "Level": 24},
        "guardian": {"ID": GUARDIAN, "Name": ftext("Guardian"), "Category": "eUnitCategory::Boss", "Race": "eRace::Machina", "Level": 25},
        "sandworm": {"ID": SANDWORM, "Name": ftext("Sandworm"), "Category": "eUnitCategory::Boss", "Race": "eRace::Insect", "Level": 28},
    }})
    write(root, f"{T}/Map/MapData/DT_MapData_00Com.json", {"Rows": {
        "Wld": {"ID": 1000, "Name": ftext("Field"), "island": "eMapIslandType::None", "GroupId": -1},
    }})
    write(root, f"{T}/Map/MapData/DT_MapData_01Gra.json", {"Rows": {
        "01Gra_40": {"ID": 3000, "Name": ftext("Grandshelt Isles"), "island": "eMapIslandType::Grandshelt", "GroupId": -1},
        "01Gra_41": {"ID": 3001, "Name": ftext("Cave"), "island": "eMapIslandType::Grandshelt", "GroupId": -1},
        "01Gra_02": {"ID": 2011, "Name": ftext("Capital"), "island": "eMapIslandType::Grandshelt", "GroupId": 2011},
    }})
    write(root, f"{T}/Shop/DT_ShopList.json", {"Rows": {
        "tools": {"ShopID": 0, "ItemList": [{"ItemId": 1, "Condition": "", "MaxOrderNum": -1, "PriceRatio": 1.0}]},
    }})
    # Round 141: a counter above 10000 opens several lists
    write(root, f"{T}/Shop/DT_VariousShopsList.json", {"Rows": {
        "armour": {"ID": ARMOR_COUNTER, "ToolShopID": -1, "WeaponShopID": -1, "ArmorShopID": ARMOR_LIST,
                   "AccessoryShopID": ACCESSORY_LIST}}})
    write(root, f"{T}/Map/Gimmick/TreasureBox/CDT_MapGimmickTreasureBox.json",
          {"Properties": {"ParentTables": [ref("DT_Dng_01Gra_40"), None, ref("DT_Town_01Gra_02")]}})
    write(root, f"{T}/Map/Gimmick/TreasureBox/DT_Dng_01Gra_40.json", {"Rows": {
        "Dng_01Gra_40_0": {"ID": 0, "mapId": 3000, "ItemId": 1, "ItemNum": 2, "Money": -1, "IsTrap": False, "battleGroupId": -1},
        "Dng_01Gra_40_1": {"ID": 1, "mapId": 3000, "ItemId": -1, "ItemNum": 1, "Money": 400, "IsTrap": False, "battleGroupId": -1},
        "Dng_01Gra_40_2": {"ID": 2, "mapId": 3000, "ItemId": 4, "ItemNum": 1, "Money": -1, "IsTrap": False, "battleGroupId": -1},
    }})
    # Rows of one table can sit in other maps: 2001:0 in a level named after the table, 3001:3 in
    # another level of its own map.
    write(root, f"{T}/Map/Gimmick/TreasureBox/DT_Town_01Gra_02.json", {"Rows": {
        "Town_01Gra_02_0": {"ID": 0, "mapId": 2001, "ItemId": 4, "ItemNum": 3, "Money": -1, "IsTrap": False, "battleGroupId": -1},
        "Town_01Gra_02_3": {"ID": 3, "mapId": 3001, "ItemId": -1, "ItemNum": 1, "Money": 300, "IsTrap": False, "battleGroupId": -1},
    }})
    # A medal shiny takes its item from the class default; a spot has none; m_UniqueId 0 is not stored.
    level = "FFRS/Content/Map/Dng/01Gra/01Gra_40/GD/Dng_01Gra_40_GD.json"
    world = "FFRS/Content/Map/Wld/GD/Wld_01Gra_GD.json"
    town = "FFRS/Content/Map/Town/01Gra/01Gra_02/GD/Town_01Gra_02_01_GD.json"
    house = "FFRS/Content/Map/Dng/01Gra/01Gra_41/GD/Dng_01Gra_41_GD.json"
    write(root, "maps/index.json", [{"path": level, "actors": 4}, {"path": world, "actors": 2},
                                    {"path": town, "actors": 1}, {"path": house, "actors": 1}])
    # Round 78: a side quest. The quest log names it; its NPC runs each step by the counter's value
    # (the condition sits on the entry that holds the event list); step 2 is a fight whose win row
    # moves the counter; step 3 has no map actor (a quest board's delivery); step 4 is the reward.
    write(root, f"{T}/Request/DT_RequestData.json", {"Rows": {"zile": {
        "ID": 13, "Name": ftext("Rear Support, Ahoy!"), "Category": "ERequestCategory::Lanzelt",
        "AcceptCondition": "{progress:28}==0", "CompletionCondition": "",
        "Prize": [{"ID": 25000, "Num": 1}, {"ID": -1, "Num": 500}, {"ID": 0, "Num": 1}]}}})
    progress = lambda value: [{"Condition": "", "ID": QUEST_COUNTER, "Value": value}]
    write(root, f"{T}/Event/TalkEvent/SubEvent/DT_TalkEventData_SubEv_Chapter01.json", {"Rows": {
        "Zairu_01": {"ProgressList": progress(10)},
        "Zairu_02": {"encountGroupId": QUEST_FIGHT, "OverwriteBattleParty": [1001]},
        "Guardian_Win": {"OnFlagList": [212], "ContinuousEventList": [{"EventId": "Guardian_After"}]},
        "Guardian_After": {"ProgressList": [{"Condition": "", "ID": 0, "Value": 2100}], "ObtainItemList": [{"ID": 4, "Num": 1}]},
        "Zairu_02_Win": {"ProgressList": progress(20)},
        "Zairu_03": {"ProgressList": progress(30)},
        # Round 88: a row on the way moves the player, and the reward row runs on that map
        "Zairu_04_Go": {"TransitionLocation": {"mapId": 2012}, "ContinuousEventList": [{"EventId": "Zairu_04"}]},
        "Zairu_04": {"ProgressList": progress(40), "ObtainItemList": [{"ID": 25000, "Num": 1}, {"ID": -1, "Num": 500}]},
        "Story": {"ProgressList": [{"Condition": "", "ID": 0, "Value": 1110}]},
        # Round 97: a one-time NPC gift sets a flag of 1400 to 1413; a talk with no item is no gift
        "Zairu_Gift": {"OnFlagList": [1400], "ObtainItemList": [{"ID": 10113, "Num": 1}, {"ID": 11014, "Num": 1}]},
        "Zairu_Hello": {"OnFlagList": [1402]},
    }})
    write(root, f"{T}/Event/TalkEvent/CDT_TalkEventData_Prod.json", {"Rows": {"Zairu_03": {"ProgressList": progress(99)}}})
    write(root, f"{T}/Encount/DT_BattleGroup.json", {"Rows": {
        "zile": {"ID": QUEST_FIGHT, "UnitIdList": [THUG], "battleFinishEventId": "Zairu_02_Win", "battleEventId": -1},
        "guardian": {"ID": GUARDIAN_GROUP, "UnitIdList": [GUARDIAN], "battleFinishEventId": "Guardian_Win", "battleEventId": 2170},
        "ipooh": {"ID": IPOOH_GROUP, "UnitIdList": [IPOOH, SANDWORM], "battleFinishEventId": "None"}}})
    # Round 133: an area's random battles, and the quest board's quests (a delivery and a hunt).
    # A row with only a thresholdList is the area's step counts.
    write(root, f"{T}/Encount/04Dir/DT_04Dir_Wld_03_Encount.json", {"Rows": {
        "g1": {"battleGroupId": IPOOH_GROUP, "encountRatio": 50}, "steps": {"thresholdList": [1, 2]}}})
    write(root, f"{T}/Encount/04Dir/DT_Dng_04Dir_41_Encount.json", {"Rows": {"g1": {"battleGroupId": QUEST_FIGHT, "encountRatio": 25}}})
    no_target = {"ID": -1, "DeliveryQuantity": -1}
    write(root, f"{T}/Request/DT_Request_QuestData.json", {"Rows": {
        "delivery": {"QuestBoardID": 1000, "QuestId": 1000, "QuestName": ftext("Rear Support"), "Condition": "{progress:28}==20",
                     "ClearConditionList": [{"ID": 20, "DeliveryQuantity": 4}, no_target],
                     "RequestData": {"EventList": ["Zairu_03"]}},
        "hunt": {"QuestBoardID": 1000, "QuestId": 1001, "QuestName": ftext("Arise, Mechabo!"), "Condition": "{progress:16}==10",
                 "ClearConditionList": [{"ID": IPOOH, "DeliveryQuantity": 2}, no_target],
                 "RequestData": {"EventList": ["C02_MechaboLvUp_00_ItemGet"]}},
        "test": {"QuestBoardID": -1, "QuestId": -1, "ClearConditionList": [no_target]}}})
    npc_steps = [("{progress:28}==0", "Zairu_01"), ("{progress:28}==10", "Zairu_02"), ("{progress:28}==30", "Zairu_04_Go"),
                 ("!{flag:1400}", "Zairu_Gift"), ("", "Zairu_Hello")]
    zile = {"Type": "BP_MapUnit_NPC_C", "Properties": {
        "m_UniqueId": 13, "m_VisiblFlagCondition": "{progress:28}<=30",
        "m_EventSettings": {"EventList": [{"Condition": c, "EventList": [{"EventId": e, "Weight": 1}]} for c, e in npc_steps]}}}
    armourer = {"Type": "BP_MapUnit_NPC_C", "Name": "BP_MapUnit_NPC_C_19", "Properties": {"ShopEntry": {"ShopID": ARMOR_COUNTER}}}
    slum_grocer = {"Type": "BP_MapUnit_NPC_C", "Name": "BP_MapUnit_NPC_C_5",
                   "Properties": {"ShopEntry": {"ShopID": 14}, "m_VisiblFlagCondition": "{progress:0}<4250"}}
    write(root, "maps/" + town, [{"Type": "BP_MapGimmick_TreasureBox_C", "Properties": {"m_Id": 0, "m_UniqueId": 4}}, zile,
                                 armourer, slum_grocer])
    write(root, "maps/" + house, [{"Type": "BP_MapGimmick_TreasureBox_C", "Properties": {"m_Id": 3, "m_UniqueId": 23}}])
    write(root, "maps/" + level, [
        {"Type": "BP_MapGimmick_TreasureBox_C", "Properties": {"m_Id": 0, "m_UniqueId": 4}, "RootLocation": {"X": 1.4, "Y": 2, "Z": 3}},
        {"Type": "BP_MapGimmick_TreasureBox002_C", "Properties": {"m_Id": 1, "m_UniqueId": 5}},
        {"Type": "BP_MapGimmick_TreasureBox_C", "Properties": {"m_UniqueId": 50}},     # no m_Id: a story chest (-1)
        {"Type": "BP_MapGimmick_BlockingBox_C", "Properties": {"m_UniqueId": 7, "VisibleCondition": "!{flag:928}"}},
        {"Type": "BP_MapTransitionTrigger_C", "Properties": {"m_UniqueId": 8, "m_MapId": 1000, "m_PointID": 10200,
                                                              "m_IsUseCondion": True, "m_Condition": "{progress:0}>=4000"}},
    ])
    write(root, "maps/" + world, [
        {"Type": "BP_MapGimmick_FieldItem_Medal_C", "Properties": {"m_UniqueId": 4}},
        {"Type": "BP_MapGimmick_FieldItem_C", "Properties": {"VisibleCondition": "{progress:8}==30"}},
        {"Type": "BP_MapAirShipLandingPoint_C", "Properties": {"m_Id": 10200, "m_Description": "landing"}},
        # Round 63: a sanctum door keeps its destinations in mTransitionDataList
        {"Type": "BP_MapTransitionTrigger_C", "Properties": {"m_UniqueId": 68, "m_MapId": 10200, "mTransitionDataList": [
            {"FlagCondition": "{progress:0}>=1095 & {flag:1003}", "mapId": 10223},
            {"FlagCondition": "{progress:0}>=1095 & !{flag:1003}", "mapId": 10203}]}},
    ])
    write(root, "maps/classes.json", {
        "BP_MapGimmick_FieldItem_Medal_C": {"super": "BP_MapGimmick_FieldItem_C", "defaults": {"m_ItemId": 25004}},
        "BP_MapGimmick_FieldItem_C": {"super": "CPP_MapGimmick_FieldItem", "defaults": {"m_Cycle": 1.2}},
        "CPP_MapGimmick_FieldItem": {"super": None, "defaults": None},
    })


def make_data(root):
    data = Path(root) / "data"
    data.mkdir()
    (data / "item_names.tsv").write_text(
        "id\tname\n1\tPotion\n3\tEther\n9500\t名前\n10100\tBroadsword\n12034\tInsulated Gloves\n13017\tAmelia\n13110\tCloud\n20005\tWhite Jade\n99\tGone\n",
        encoding="utf-8")
    (data / "chests.tsv").write_text(
        "row\tmapId\tID\tItemId\tItemNum\tMoney\tIsTrap\tbattleGroupId\n"
        "Dng_01Gra_40_0\t3000\t0\t1\t3\t-1\tfalse\t-1\n"
        "Dng_01Gra_40_1\t3000\t1\t-1\t1\t400\tfalse\t-1\n", encoding="utf-8")
    (data / "shinies.tsv").write_text(
        "kind\tmap\tuid\trow\titem\tcount\tmoney\tvisible\n"
        "shiny\t1000\t4\tBP_MapGimmick_FieldItem_Medal_C\t25004\t1\t-1\t\n"
        "shiny\t2015\t4\tBP_MapGimmick_FieldItem_Medal_C\t25004\t1\t-1\t\n", encoding="utf-8")
    return data


def tsv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def main():
    with tempfile.TemporaryDirectory() as tmp:
        make_dump(os.path.join(tmp, "dump"))
        data = make_data(tmp)
        gen.DUMP, gen.DATA, gen.OUT = os.path.join(tmp, "dump"), str(data), str(data / "game")
        sys.argv = ["gen_from_dump.py", "--check"]
        out = io.StringIO()
        with redirect_stdout(out):
            gen.main()
        log = out.getvalue()
        game = data / "game"

        items = {r["id"]: r for r in tsv(game / "items.tsv")}
        assert list(items) == ["1", "3", "9500", "10100", "12034", "13017", "13110", "20005"], list(items)
        assert items["3"]["name"] == "Ether", items["3"]              # stripped
        assert items["9500"]["name"] == "名前", items["9500"]          # missing English -> Japanese
        assert items["10100"]["detail"] == "Sword" and items["10100"]["table"] == "equipment"
        assert items["20005"]["type"] == "Valuable"

        units = {r["id"]: r for r in tsv(game / "units.tsv")}
        assert units["1001"]["category"] == "Playable" and units["10452"]["name"] == "Ifrit"

        caps = [(r["source"], r["id"], r["level"], r["capability"], r["who"]) for r in tsv(game / "capabilities.tsv")]
        assert caps == [("party", "1003", "3", "heal", ""), ("vision", "13017", "0", "earth_magic", ""),
                        ("vision", "13017", "1", "resist_lightning", ""),
                        ("mastery", "13017", "9", "earth_magic", ""),
                        ("mastery", "13017", "1", "resist_lightning", ""),
                        ("gear", "12034", "0", "resist_lightning", "1003,1004")], caps

        skills = [(r["unit"], r["level"], r["skill"], r["name"], r["kind"], r["source"]) for r in tsv(game / "party_skills.tsv")]
        assert skills == [("1001", "43", "401130", "The Power Within", "skill", "story"),
                          ("1003", "1", "403040", "Holy Ray", "limit_burst", "level"),
                          ("1003", "3", "210010", "Cure", "skill", "level"),
                          ("1003", "40", "210190", "Holy", "skill", "story"),
                          ("1004", "0", "404110", "Mechabo Tackle", "skill", "quest"),
                          ("1004", "30", "404030", "Enterprise Airstrike", "limit_burst", "story")], skills

        awake = [(r["vision"], r["vision_name"], r["level"], r["mastery"], r["slot"], r["kind"], r["skill"], r["name"], r["command"])
                 for r in tsv(game / "vision_awakening.tsv")]
        assert awake == [("13017", "Amelia", "0", "0", "1", "active", "220210", "Stone", "1"),
                         ("13017", "Amelia", "1", "1", "2", "passive", "1250", "Resist Lightning", "")], awake

        ranks = [(r["vision_name"], r["rank"], r["mrp"], r["kind"], r["name"]) for r in tsv(game / "vision_mastery.tsv")]
        assert ranks == [("Amelia", "1", "10", "passive", "Resist Lightning"),
                         ("Amelia", "9", "4195", "active", "Stone")], ranks

        maps = {r["key"]: r["id"] for r in tsv(game / "maps.tsv")}
        assert maps == {"Wld": "1000", "01Gra_40": "3000", "01Gra_41": "3001", "01Gra_02": "2011"}, maps
        assert tsv(game / "shops.tsv")[0]["item"] == "1"
        npcs = [(r["actor"], r["entry"], r["shop"], r["visible"]) for r in tsv(game / "shop_npcs.tsv")]
        assert npcs == [("BP_MapUnit_NPC_C_19", str(ARMOR_COUNTER), str(ARMOR_LIST), ""),
                        ("BP_MapUnit_NPC_C_19", str(ARMOR_COUNTER), str(ACCESSORY_LIST), ""),
                        ("BP_MapUnit_NPC_C_5", "14", "14", "{progress:0}<4250")], npcs
        # Where each shopkeeper and fight trigger stands, for the PopTracker pins (2026-12-20).
        assert {"x", "y", "z"} <= set(tsv(game / "shop_npcs.tsv")[0]), "shop_npcs has positions"
        assert {"x", "y", "z"} <= set(tsv(game / "event_fights.tsv")[0]), "event_fights has positions"
        # Round 56: Oblivion Palace's chests, in chest order, with the shards each needs in all
        shard_rows = tsv(game / "shard_chests.tsv")
        assert [(r["map"], r["chest"], r["shards"]) for r in shard_rows] == [("2031", "0", "3"), ("2031", "1", "6")], shard_rows
        assert shard_rows[0]["room"] == "1-Star Chamber" and shard_rows[0]["condition"] == "{progress:43}==10"

        chests = tsv(game / "chests.tsv")
        assert [c["row"] for c in chests] == ["Dng_01Gra_40_0", "Dng_01Gra_40_1", "Dng_01Gra_40_2",
                                              "Town_01Gra_02_0", "Town_01Gra_02_3"]
        assert chests[1]["Money"] == "400" and chests[0]["IsTrap"] == "false"
        boxes_of = {c["row"]: c["boxes"] for c in chests}
        assert boxes_of["Dng_01Gra_40_0"] == "Dng_01Gra_40:4", boxes_of
        assert boxes_of["Dng_01Gra_40_2"] == "", boxes_of                       # no box: not a location
        assert boxes_of["Town_01Gra_02_0"] == "Town_01Gra_02_01:4", boxes_of    # by table name
        assert boxes_of["Town_01Gra_02_3"] == "Dng_01Gra_41:23", boxes_of       # by map

        boxes = tsv(game / "treasure_actors.tsv")
        assert [(b["map"], b["ID"], b["uid"]) for b in boxes] == [
            ("2011", "0", "4"), ("3000", "-1", "50"), ("3000", "0", "4"), ("3000", "1", "5"), ("3001", "3", "23")], boxes
        assert boxes[2]["x"] == "1", boxes[2]

        fields = {(r["map"], r["uid"]): r for r in tsv(game / "field_items.tsv")}
        assert fields[("1000", "4")]["item"] == "25004" and fields[("1000", "4")]["kind"] == "shiny"
        assert fields[("1000", "0")]["kind"] == "spot" and fields[("1000", "0")]["visible"] == "{progress:8}==30"

        trans = tsv(game / "transitions.tsv")
        assert trans[0]["map"] == "3000" and trans[0]["toMap"] == "1000" and trans[0]["condition"] == "{progress:0}>=4000"
        door = next(r for r in trans if r["uid"] == "68")
        assert door["destinations"] == ("10223[{progress:0}>=1095 & {flag:1003}]; 10203[{progress:0}>=1095 & !{flag:1003}]"), door
        assert trans[0]["destinations"] == ""

        gimmicks = {r["class"]: r for r in tsv(game / "gimmicks.tsv")}
        assert gimmicks["BP_MapGimmick_BlockingBox_C"]["condition"] == "!{flag:928}"
        assert gimmicks["BP_MapAirShipLandingPoint_C"]["id"] == "10200"

        quests = tsv(game / "quests.tsv")
        assert [(q["id"], q["name"], q["category"], q["prize"]) for q in quests] == [
            ("13", "Rear Support, Ahoy!", "Lanzelt", "25000:1 -1:500")], quests
        steps = [(s["counter"], s["value"], s["row"], s["map"], s["start"], s["condition"], s["fights"], s["gifts"], s["at"])
                 for s in tsv(game / "quest_steps.tsv")]
        assert steps == [
            ("28", "10", "Zairu_01", "2011", "Zairu_01", "{progress:28}==0", "", "", "2011"),
            ("28", "20", "Zairu_02_Win", "2011", "Zairu_02", "{progress:28}==10", "9001", "", "2011"),
            ("28", "30", "Zairu_03", "", "", "", "", "", ""),       # no actor leads to it; not the CDT copy's 99
            ("28", "40", "Zairu_04", "2011", "Zairu_04_Go", "{progress:28}==30", "", "25000:1 -1:500", "2012"),
        ], steps                                               # the story counter's rows are left out
        gifts = [(g["flag"], g["row"], g["map"], g["condition"], g["gifts"]) for g in tsv(game / "gifts.tsv")]
        assert all(g["x"] and g["y"] for g in tsv(game / "gifts.tsv")), "round 98: where the NPC stands"
        assert gifts == [("1400", "Zairu_Gift", "2011", "!{flag:1400}", "10113:1 11014:1")], gifts
        board = [(b["quest"], b["condition"], b["target"], b["count"], b["event"]) for b in tsv(game / "board_quests.tsv")]
        assert board == [("1000", "{progress:28}==20", "20", "4", "Zairu_03"),
                         ("1001", "{progress:16}==10", str(IPOOH), "2", "C02_MechaboLvUp_00_ItemGet")], board
        battles = [(e["area"], e["group"], e["ratio"], e["units"]) for e in tsv(game / "encounters.tsv")]
        assert battles == [("04Dir_Wld_03", str(IPOOH_GROUP), "50", f"{IPOOH} {SANDWORM}"),
                           ("Dng_04Dir_41", str(QUEST_FIGHT), "25", str(THUG))], battles
        fights = [(f["group"], f["units"], f["boss"], f["battle_event"], f["win_flags"], f["win_progress"], f["win_items"],
                   f["row"], f["party"], f["map"], f["condition"]) for f in tsv(game / "event_fights.tsv")]
        assert fights == [
            # a talk row starts it, from the NPC's entry on map 2011; a random group too, but started
            (str(QUEST_FIGHT), "Thug", "false", "-1", "", "28=20", "", "Zairu_02", "1001", "2011", "{progress:28}==10"),
            # a Boss no talk row starts: listed with no row; its win row and the row after it count
            (str(GUARDIAN_GROUP), "Guardian", "true", "2170", "212", "0=2100", "4:1", "", "", "", ""),
        ], fights                                              # the Sandworm's random battle is left out

        land = [(r["map"], r["area"], r["texture"], r["world_x"], r["box_y"], r["priority"], r["camera_height"])
                for r in tsv(game / "land_capture.tsv")]
        assert land == [
            ("1000", "1", "Debug/UI/Textures/MapCapture/Wld/Wld_1", "20200.0", "9000.0", "18", "4500.0"),  # Debug only
            ("2000", "1", "UI/Textures/MapCapture/Town_01Gra_20/Town_01Gra_20_1", "3800.0", "6450.0", "0", "3225.0"),
            ("2000", "2", "UI/Textures/MapCapture/Town_01Gra_20/Town_01Gra_20_2", "13900.0", "1300.0", "1", "900.0"),
        ], land

        # The comparison with data/*.tsv.
        assert "missing from item_names.tsv" not in log, log
        assert "not in the game tables: 99 Gone" in log, log
        assert "name differs: 20005" in log, log
        assert "differs: Dng_01Gra_40_0: ItemNum 3 -> 2" in log, log
        assert "seen in game but not placed on a map: map 2015 uid 4" in log, log
        assert "table row with no box on any map: Dng_01Gra_40_2" in log, log
        assert "box with no table row: map 3000 ID -1 uid 50" in log, log
        assert "not seen in game yet: 1" in log, log
    print("ok")


if __name__ == "__main__":
    main()
