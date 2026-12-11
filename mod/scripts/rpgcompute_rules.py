"""Builds mod/src/RPGCompute.ec: the decompiled v1.6 RPGCompute source (v16src/RPGCompute.placeholders.ec) with the
TW Respawn magic/item rule changes. Each edit must match the original text exactly once; nothing is written if any
edit fails.
usage: python apply_rpg_rules.py <pristine.ec> <out.ec>"""
import sys

I8, I12, I16 = ' ' * 8, ' ' * 12, ' ' * 16

EDITS = [
    # --- the mod's helpers (no new globals: the variable block keeps its size)
    ('includes',
     '    int g36[6];\n',
     '    int g36[6];\n#define TWR_NO_UI\n#include "TWRConfig.ech"\n#include "TWRItems.ech"\n#include "TWRLoot.ech"\n\n'),
    # --- hand-placed containers (not MARKER_CHEST random-loot chests) refill and relock too (DefaultEventOpenContainerObject)
    ('other containers refill',
     '        } else if (a2.IsContainer()) {\n            if (a3 && !(sub_12044(a2, a1, a5, a6, a7))) {\n                return 0;\n            }\n            return 1;\n',
     '        } else if (a2.IsContainer()) {\n            return TWR_OtherContainerOpen(a1, a2, a3, a5, a6, a7);\n'),
    # --- level / summon-level boosters keep adding levels past the 5th card (GetPowerUpCardsValueSum)
    ('level boosters',
     I16 + 'loc3 = a1.GetPowerUpMagicCardCountOnSlot(a2, loc1);\n'
     + I16 + 'if (loc3 < 2) {\n' + I16 + '    loc4 = 10;\n' + I16 + '}\n'
     + I16 + 'if (loc3 == 2) {\n' + I16 + '    loc4 = 15;\n' + I16 + '}\n'
     + I16 + 'if (loc3 == 3) {\n' + I16 + '    loc4 = 19;\n' + I16 + '}\n'
     + I16 + 'if (loc3 == 4) {\n' + I16 + '    loc4 = 22;\n' + I16 + '}\n'
     + I16 + 'if (loc3 > 4) {\n' + I16 + '    loc4 = 25;\n' + I16 + '}\n'
     + I16 + 'loc3 = loc5.GetPowerUpValue() * loc4 / 10;\n',
     I16 + 'loc3 = TWR_LevelBoost(loc5.GetPowerUpValue(), a1.GetPowerUpMagicCardCountOnSlot(a2, loc1));\n'),
    # --- damage / duration / mana-saver boosters keep working past 5 (MultiplyValueByPowerUpCards)
    ('booster tenths',
     I16 + 'loc4 = a2.GetPowerUpMagicCardCountOnSlot(a3, loc1);\n'
     + I16 + 'if (loc4 < 2) {\n' + I16 + '    loc3 = 10;\n' + I16 + '}\n'
     + I16 + 'if (loc4 == 2) {\n' + I16 + '    loc3 = 15;\n' + I16 + '}\n'
     + I16 + 'if (loc4 == 3) {\n' + I16 + '    loc3 = 19;\n' + I16 + '}\n'
     + I16 + 'if (loc4 == 4) {\n' + I16 + '    loc3 = 22;\n' + I16 + '}\n'
     + I16 + 'if (loc4 > 4) {\n' + I16 + '    loc3 = 25;\n' + I16 + '}\n',
     I16 + 'loc4 = a2.GetPowerUpMagicCardCountOnSlot(a3, loc1);\n'
     + I16 + 'loc3 = TWR_BoosterTenths(loc4);\n'),
    # --- mana: stacked spell cards cost more; mana savers on the mod's curve (GetMagicManaUse)
    ('mana',
     I8 + 'loc6 = sub_53533(loc5, a1, a2, 2, -1);\n' + I8 + 'loc5 = sub_109(loc6, loc5 / 10, 1);\n',
     I8 + 'loc5 = TWR_StackedMana(loc5, a1.GetMagicCardOnSlotCount(a2));\n'
     + I8 + 'if (TWR_CF("ManaSaverCurve", TWR_DEF_MANA_CURVE)) {\n'
     + I12 + 'loc5 = TWR_ManaAfterSavers(loc5, TWR_BoosterCount(a1, a2, 2), TWR_BoosterValue(a1, a2, 2), a1.GetUnitValues().GetPoint(ePointsMagic));\n'
     + I8 + '} else {\n'
     + I12 + 'loc6 = sub_53533(loc5, a1, a2, 2, -1);\n' + I12 + 'loc5 = sub_109(loc6, loc5 / 10, 1);\n'
     + I8 + '}\n'),
    # --- spell damage: the held staff's element boosts its school; a summon's bonus (InitMagicMissile)
    ('spell damage',
     I8 + 'if (loc9) {\n' + I12 + 'a1.UpdateChangedUnitValues();\n' + I8 + '}\n'
     + I8 + 'loc5 = 0;\n' + I8 + 'for (; loc5 < 8;) {\n' + I12 + 'loc6 = a4.GetMinDamage(loc5);\n',
     I8 + 'if (loc9) {\n' + I12 + 'a1.UpdateChangedUnitValues();\n' + I8 + '}\n'
     + I8 + 'loc1 = TWR_AddHundredths(loc1, TWR_StaffSpellBonus(a1, a1.GetMagicCardParamsOnSlot(a2).GetMagicSchool()));\n'
     + I8 + 'loc1 = loc1 * TWR_SummonDamagePercent(a1) / 100;\n'
     + I8 + 'loc1 = TWR_SpellCrit(a1, loc1);\n'
     + I8 + 'loc1 = TWR_SpellFinal(a1, loc1);\n'
     + I8 + 'loc5 = 0;\n' + I8 + 'for (; loc5 < 8;) {\n' + I12 + 'loc6 = a4.GetMinDamage(loc5);\n'),
    # --- summon count (GetMagicSummonCount)
    ('summon count',
     I8 + 'loc3 = sub_39(loc3, 3);\n' + I8 + 'return loc3;\n',
     I8 + 'if (a1.IsHeroUnit()) {\n'
     + I12 + 'loc3 = TWR_SummonCount(a1, loc3, a1.GetUnitValues().GetSkill(17 + a1.GetMagicCardParamsOnSlot(a2).GetMagicSchool()));\n'
     + I8 + '}\n'
     + I8 + 'loc3 = sub_39(loc3, 3);\n' + I8 + 'return loc3;\n'),
    # --- summon level (GetMagicSummonLevels)
    ('summon level',
     I8 + 'a7 = a7 + loc5;\n    }\n',
     I8 + 'a7 = a7 + loc5;\n'
     + I8 + 'loc6 = TWR_SummonLevel(a1, a3, a1.GetUnitValues().GetSkill(17 + loc8.GetMagicSchool()), loc8.GetRequiredMagicSchoolSkill(), loc3) - a3;\n'
     + I8 + 'a3 = a3 + loc6;\n' + I8 + 'a4 = a4 + loc6;\n' + I8 + 'a5 = a5 + loc6;\n' + I8 + 'a6 = a6 + loc6;\n' + I8 + 'a7 = a7 + loc6;\n'
     + '    }\n'),
    # --- summon damage/protection bonus from spell-level boosters (FinishMagicSummonedUnit)
    ('summon boost',
     I12 + 'a3.SetTimedLife(loc3);\n' + I8 + '}\n' + I8 + 'GetCampaign().CommandMessage(33, 32, a1);\n',
     I12 + 'a3.SetTimedLife(loc3);\n' + I8 + '}\n'
     + I8 + 'if (a1.IsHeroUnit()) {\n'
     + I12 + 'loc2 = TWR_SummonBoost(TWR_BoosterCount(a1, a2, 3));\n'
     + I12 + 'if (loc2 > 0) {\n'
     + I16 + 'a3.SetAttribute("TWRB", loc2);\n'
     + I16 + 'a3.UpdateChangedUnitValues();\n'
     + I12 + '}\n'
     + I8 + '}\n'
     + I8 + 'GetCampaign().CommandMessage(33, 32, a1);\n'),
    # --- summon protections (unit values recalculation)
    ('summon protect',
     I12 + 'a3.SetProtect(loc3, sub_74(loc8, 0));\n' + I12 + 'loc3++;\n' + I8 + '}\n',
     I12 + 'a3.SetProtect(loc3, sub_74(loc8, 0));\n' + I12 + 'loc3++;\n' + I8 + '}\n'
     + I8 + 'TWR_ApplySummonProtect(a1, a3, 4);\n'),
    # --- summon weapon/melee damage (InitMissile)
    ('summon bow damage',
     I12 + 'sub_9474(a1, a3, a4, loc10, loc9, a5, a6, loc1, loc2);\n',
     I12 + 'loc1 = loc1 * TWR_SummonDamagePercent(a1) / 100;\n'
     + I12 + 'sub_9474(a1, a3, a4, loc10, loc9, a5, a6, loc1, loc2);\n'),
    ('summon melee damage',
     I12 + 'sub_10040(a1, a3, a5, a6, a1.IsOnHorse(), loc1, loc2);\n',
     I12 + 'loc1 = loc1 * TWR_SummonDamagePercent(a1) / 100;\n'
     + I12 + 'sub_10040(a1, a3, a5, a6, a1.IsOnHorse(), loc1, loc2);\n'),
    # --- weapon damage per type: elemental damage grows with weapon class; a staff's jewel adds to the staff's own
    #     element; staffs: tier percent, and enemies' staffs count at most their loot level
    ('weapon damage',
     I8 + 'loc2 = sub_292(a2.GetLevel());\n'
     + I8 + 'loc3 = sub_577(loc2, sub_39(50, a2.GetMultiplied()));\n'
     + I8 + 'if (a4 > 2 && a2.GetWeaponExtraDamageType() == a4) {\n'
     + I12 + 'loc1 = loc2 * a2.GetWeaponExtraDamagePercent() / 100;\n'
     + I8 + '} else {\n'
     + I12 + 'loc7 = a3.GetMinDamage(a4) * a2.GetWeaponVarMin() / 100;\n'
     + I12 + 'loc8 = a3.GetMaxDamage(a4) * a2.GetWeaponVarMax() / 100;\n'
     + I12 + 'if (a5 >= 100) {\n' + I16 + 'a5 = 100;\n' + I12 + '}\n'
     + I12 + 'loc4 = (loc8 - loc7) * a5 / 100 + loc7;\n'
     + I12 + 'loc1 = (loc3 + a6) * loc4 / 100;\n'
     + I8 + '}\n',
     I8 + 'loc2 = sub_292(TWR_WeaponDamageLevel(a1, a2, a3));\n'
     + I8 + 'loc3 = sub_577(loc2, sub_39(50, a2.GetMultiplied()));\n'
     + I8 + 'loc1 = 0;\n'
     + I8 + 'if (a4 > 2 && a2.GetWeaponExtraDamageType() == a4) {\n'
     + I12 + 'if (TWR_CF("ElementalUsesClass", TWR_DEF_ELEMENTAL_CLASS)) {\n'
     + I16 + 'loc1 = loc3 * a2.GetWeaponExtraDamagePercent() / 100;\n'
     + I12 + '} else {\n'
     + I16 + 'loc1 = loc2 * a2.GetWeaponExtraDamagePercent() / 100;\n'
     + I12 + '}\n'
     + I8 + '}\n'
     + I8 + 'if (!(a4 > 2 && a2.GetWeaponExtraDamageType() == a4) || TWR_StaffAddsNative(a3)) {\n'
     + I12 + 'loc7 = a3.GetMinDamage(a4) * a2.GetWeaponVarMin() / 100;\n'
     + I12 + 'loc8 = a3.GetMaxDamage(a4) * a2.GetWeaponVarMax() / 100;\n'
     + I12 + 'if (a5 >= 100) {\n' + I16 + 'a5 = 100;\n' + I12 + '}\n'
     + I12 + 'loc4 = (loc8 - loc7) * a5 / 100 + loc7;\n'
     + I12 + 'loc1 = loc1 + (loc3 + a6) * loc4 / 100;\n'
     + I8 + '}\n'
     + I8 + 'loc1 = loc1 * TWR_StaffTierPercent(a1, a3) / 100;\n'),
    # --- a 0% element (a staff's school mark) shows no hit effect
    ('hit effect',
     I8 + 'loc6 = a3.GetWeaponExtraDamageType();\n' + I8 + 'if (loc6 == 6) {\n' + I12 + 'a2.SetTargetForcefieldType(4);\n',
     I8 + 'loc6 = a3.GetWeaponExtraDamageType();\n'
     + I8 + 'if (a3.GetWeaponExtraDamagePercent() <= 0) {\n' + I12 + 'loc6 = 0;\n' + I8 + '}\n'
     + I8 + 'if (loc6 == 6) {\n' + I12 + 'a2.SetTargetForcefieldType(4);\n'),
    # --- merging weapons: the weaker one's elemental percent on the jewel curve (JoinInventoryWeapons)
    ('merge elemental',
     I8 + 'if (loc1 > 0 && loc2 > 0) {\n'
     + I12 + 'if (loc1 > loc2) {\n' + I16 + 'loc2 = loc2 / 2;\n' + I12 + '} else {\n' + I16 + 'loc1 = loc1 / 2;\n' + I12 + '}\n'
     + I8 + '}\n',
     I8 + 'if (loc1 > 0 && loc2 > 0) {\n'
     + I12 + 'if (TWR_CF("MergeElementalCurve", TWR_DEF_MERGE_ELEMENTAL)) {\n'
     + I16 + 'if (loc1 > loc2) {\n' + I16 + '    loc1 = TWR_AddElemental(loc1, loc2, 5000);\n' + I16 + '} else {\n'
     + I16 + '    loc1 = TWR_AddElemental(loc2, loc1, 5000);\n' + I16 + '}\n'
     + I16 + 'loc2 = 0;\n'
     + I12 + '} else if (loc1 > loc2) {\n' + I16 + 'loc2 = loc2 / 2;\n' + I12 + '} else {\n' + I16 + 'loc1 = loc1 / 2;\n' + I12 + '}\n'
     + I8 + '}\n'),
    # --- jewels may go into staffs (CanJoinInventoryEquipmentWithSpecialArtefact)
    ('jewels on staffs',
     I8 + 'if (a4.GetJoinEquipmentType() != a2.GetType()) {\n' + I12 + 'return 0;\n' + I8 + '}\n' + I8 + 'return 1;\n',
     I8 + 'if (a4.GetJoinEquipmentType() != a2.GetType()) {\n'
     + I12 + 'if (a4.GetJoinEquipmentType() != eEqTypeWeapon || a2.GetType() != eEqTypeMagicClub) {\n' + I16 + 'return 0;\n' + I12 + '}\n'
     + I12 + 'if (!(TWR_CF("JewelsOnStaffs", TWR_DEF_JEWELS_ON_STAFFS))) {\n' + I16 + 'return 0;\n' + I12 + '}\n'
     + I8 + '}\n' + I8 + 'return 1;\n'),
    # --- a held staff takes only its school's jewel (CanJoinInventoryWeaponWithSpecialArtefact)
    ('staff school jewel',
     I8 + 'if (a3.GetWeaponExtraDamageType() >= 3 && a3.GetWeaponExtraDamageType() != a4.GetJoinValueType()) {\n',
     I8 + 'if (a2.GetType() == eEqTypeMagicClub && TWR_CF("StaffSchoolJewels", TWR_DEF_STAFF_SCHOOL_JEWELS)) {\n'
     + I12 + 'loc1 = TWR_HeldStaffElement(a1, a3);\n'
     + I12 + 'if (loc1 > 0) {\n'
     + I16 + 'if (a4.GetJoinValueType() != loc1) {\n' + I16 + '    return 0;\n' + I16 + '}\n'
     + I16 + 'return 1;\n'
     + I12 + '}\n'
     + I8 + '}\n'
     + I8 + 'if (a3.GetWeaponExtraDamageType() >= 3 && a3.GetWeaponExtraDamageType() != a4.GetJoinValueType()) {\n'),
    ('staff school jewel local',
     '    function int sub_51113(unit a1, WeaponParams a2, EquipmentValues a3, SpecialArtefactParams a4)\n    {\n',
     '    function int sub_51113(unit a1, WeaponParams a2, EquipmentValues a3, SpecialArtefactParams a4)\n    {\n'
     + I8 + 'int loc1;\n'),
    # --- jewels on the smooth curve (JoinInventoryWeaponWithSpecialArtefact)
    ('jewel curve',
     I8 + 'loc2 = 100;\n' + I8 + 'if (loc1 > 100) {\n' + I12 + 'loc2 = 100 / (1 + loc1 / 100);\n' + I8 + '}\n'
     + I8 + 'a3.SetWeaponExtraDamagePercent(loc1 + a4.GetJoinAddValue() * loc2 / 100);\n',
     I8 + 'loc2 = 100;\n' + I8 + 'if (loc1 > 100) {\n' + I12 + 'loc2 = 100 / (1 + loc1 / 100);\n' + I8 + '}\n'
     + I8 + 'if (TWR_CF("JewelCurve", TWR_DEF_JEWEL_CURVE)) {\n'
     + I12 + 'a3.SetWeaponExtraDamagePercent(TWR_AddElemental(loc1, a4.GetJoinAddValue(), 10000));\n'
     + I8 + '} else {\n'
     + I12 + 'a3.SetWeaponExtraDamagePercent(loc1 + a4.GetJoinAddValue() * loc2 / 100);\n'
     + I8 + '}\n'),
    # --- class gain above class 10 (CalculateMultipliedValue)
    ('class floor',
     I8 + '} else {\n' + I12 + 'loc1 = 180 + 5 * a2;\n' + I8 + '}\n',
     I8 + '} else {\n' + I12 + 'loc1 = TWR_ClassPercent(a2);\n' + I8 + '}\n'),
    # --- new staffs carry their school's element and get a level near the hero's (InitMagicClub, InitBrokenMagicClub)
    ('staff school init',
     I8 + 'sub_8159(a1, a2, a3, a4, a5);\n' + I8 + 'a1.SetCurrMana(a2.GetMaxMana());\n',
     I8 + 'sub_8159(a1, a2, TWR_StaffLevel(a2, a3), a4, a5);\n'
     + I8 + 'if (TWR_StaffSchoolInit(a1, a2)) {\n' + I12 + 'sub_7750(a2, a1);\n' + I8 + '}\n'
     + I8 + 'a1.SetCurrMana(a2.GetMaxMana());\n'),
    ('broken staff school',
     I8 + 'sub_8932(a1, a2, a3, a4);\n' + I8 + 'a3.SetCurrMana(sub_39(a1.GetCurrMana(), a4.GetMaxMana()));\n',
     I8 + 'sub_8932(a1, a2, a3, a4);\n'
     + I8 + 'if (TWR_StaffSchoolInit(a3, a4)) {\n' + I12 + 'sub_7750(a4, a3);\n' + I8 + '}\n'
     + I8 + 'a3.SetCurrMana(sub_39(a1.GetCurrMana(), a4.GetMaxMana()));\n'),
    # --- new robes roll their stats (InitEquipment, after the look is chosen)
    ('robe init',
     I16 + 'a5 = ((((a3 - 1) / 6 * 10 + 1)) + Rand(3)) + 3 * ((a3 - 1) / 3 % 2);\n'
     + I12 + '}\n' + I8 + '}\n' + I8 + 'a1.SetMeshNum(a5);\n    }\n',
     I16 + 'a5 = ((((a3 - 1) / 6 * 10 + 1)) + Rand(3)) + 3 * ((a3 - 1) / 3 % 2);\n'
     + I12 + '}\n' + I8 + '}\n' + I8 + 'a1.SetMeshNum(a5);\n'
     + I8 + 'TWR_RobeInit(a1, a2);\n    }\n'),
    # --- merging two robes keeps the target robe's main stats (JoinInventoryEquipments)
    ('robe join',
     I8 + 'a5.SetPrice(sub_2753(a5, a2));\n',
     I8 + 'TWR_MergeStatLimits(a2, a3, a4, a5);\n'
     + I8 + 'TWR_MergeBestBase(a2, a3, a4, a5);\n'
     + I8 + 'TWR_RobeJoin(a2, a3, a4, a5);\n'
     + I8 + 'a5.SetPrice(sub_2753(a5, a2));\n'),
    # --- the worn robe's Willpower conversions (unit values recalculation, after the attributes are summed)
    ('robe convert',
     I8 + 'loc9 = a3.GetPoint(2);\n',
     I8 + 'TWR_RobeApply(a1, a3);\n'
     + I8 + 'loc9 = a3.GetPoint(2);\n'),
    # --- merging weapons/staffs keeps the better damage roll instead of the new one (JoinInventoryWeapons)
    ('merge best roll',
     I8 + 'a5.SetWeaponVarMax(loc6);\n',
     I8 + 'a5.SetWeaponVarMax(loc6);\n' + I8 + 'TWR_MergeBestRoll(a3, a4, a5);\n'),
    # --- unlimited merging (MergeUnlimited): never refused, the count keeps rising, each stat has its own limit
    ('merge never refused',
     '        if (a2.GetType() == 7) {\n            return 0;\n        }\n        if (a2.GetType() == 4) {\n',
     '        if (a2.GetType() == 7) {\n            return 0;\n        }\n        if (TWR_MergeUnlimited()) {\n            return 1;\n        }\n        if (a2.GetType() == 4) {\n'),
    ('merge count',
     '        a5.SetMultiplied(sub_39(50, a3.GetMultiplied() + a4.GetMultiplied()));\n',
     '        a5.SetMultiplied(TWR_MergeCount(a3.GetMultiplied() + a4.GetMultiplied()));\n'),
    ('merge count price',
     '        MagicCardParams loc6;\n        if (a1.GetMultiplied() > 50) {\n            a1.SetMultiplied(50);\n        }\n        loc5 = 9 + a1.GetMultiplied();\n',
     '        MagicCardParams loc6;\n        loc5 = 9 + sub_39(50, a1.GetMultiplied());\n'),
    ('merge count price 2',
     '        loc2 = a1.GetMultiplied() * 10;\n',
     '        loc2 = sub_39(50, a1.GetMultiplied()) * 10;\n'),
    ('merge count armour',
     '        if (a1.GetMultiplied() > 50) {\n            a1.SetMultiplied(50);\n        }\n        if (a2.GetType() == 1) {\n',
     '        if (a2.GetType() == 1) {\n'),
    ('merge count parry',
     '            if (a1.GetMultiplied() > 50) {\n                a1.SetMultiplied(50);\n            }\n            loc3 = a1.GetMultiplied();\n            loc1 = sub_938',
     '            loc3 = sub_39(50, a1.GetMultiplied());\n            loc1 = sub_938'),
    ('merge count broken weapon',
     '        a3.SetMultiplied(sub_39(50, a1.GetMultiplied()));\n',
     '        a3.SetMultiplied(TWR_MergeCount(a1.GetMultiplied()));\n'),
    ('merge count tooltip',
     'loc7.Format("<0xFFAAAAAA>%s %d<*>", loc8, sub_39(50, a4.GetMultiplied()));',
     'loc7.Format("<0xFFAAAAAA>%s %d<*>", loc8, a4.GetMultiplied());'),
    ('merge element limit',
     '            a5.SetWeaponExtraDamagePercent(loc1 + loc2);\n',
     '            a5.SetWeaponExtraDamagePercent(TWR_MergeElementCapped(a2, a3, a4, loc1 + loc2));\n'),
    # --- "Add to Damage" adds to the weapon's base damage (before its damage-type percents): say so
    ('damage param name',
     '        g2[1].Translate("translateAddParamDamage");\n',
     '        g2[1].Copy("Add to Base Damage:");\n'),
    # --- weapon and bow tooltips count the item's own Add to Base Damage, as attacks do
    ('weapon tooltip damage param',
     '            loc3 = sub_6159(a1, a4, a5, loc2, 0, 0, 1);\n            loc4 = sub_6159(a1, a4, a5, loc2, 100, 0, 1);\n            if (loc4 > 0) {\n                if (loc2 < 3) {\n',
     '            loc3 = sub_6159(a1, a4, a5, loc2, 0, a4.GetAddParam(1), 1);\n            loc4 = sub_6159(a1, a4, a5, loc2, 100, a4.GetAddParam(1), 1);\n            if (loc4 > 0) {\n                if (loc2 < 3) {\n'),
    ('bow tooltip damage param',
     'loc1.Format("<0xFFFF88AA>%s:  %d<*>", g10[8], sub_7001(a4, a5));',
     'loc1.Format("<0xFFFF88AA>%s:  %d<*>", g10[8], sub_7001(a4, a5) + a4.GetAddParam(1));'),
    # --- armour protection lines were padded to 3 digits ("Fire:   5"), which looked like tab gaps in shops
    ('armour protection spacing',
     'loc7.Format("<0xFF90FF90>%s: %3d<*>", g11[loc2], loc3);',
     'loc7.Format("<0xFF90FF90>%s: %d<*>", g11[loc2], loc3);'),
    # --- damage spells get the caster's gear Add to Base Damage on their base damage (InitMagicMissile)
    ('spell base damage',
     '        loc13 = a1.GetMagicCardIDOnSlot(a2);\n        loc1 = sub_53927(a1, a2);\n',
     '        loc13 = a1.GetMagicCardIDOnSlot(a2);\n        loc1 = TWR_SpellBaseDamage(a1, sub_53927(a1, a2));\n'),
    # --- the renamed line also for saves made before: the name strings live in the save, so set it where it's shown
    ('damage param name in saves',
     '            loc1 = 0;\n            for (; loc1 < 6;) {\n                if (a4.GetAddParam(loc1) != 0) {\n',
     '            g2[1].Copy("Add to Base Damage:");\n            loc1 = 0;\n            for (; loc1 < 6;) {\n                if (a4.GetAddParam(loc1) != 0) {\n'),
    # --- a container due to refill and relock shows its lock again, and needs a lockpick to start opening
    ('relocked container icon',
     '        } else if (a2.IsContainer()) {\n            if (a2.WasObjectOpen()) {\n                a4 = 1;\n                return;\n            }\n',
     '        } else if (a2.IsContainer()) {\n            if (a2.WasObjectOpen() && !(TWR_ContainerRelocks(a2))) {\n                a4 = 1;\n                return;\n            }\n'),
    ('relocked container open',
     '        } else if (a2.IsContainer()) {\n            if (a2.WasObjectOpen()) {\n                a3 = 1;\n                return 1;\n            }\n',
     '        } else if (a2.IsContainer()) {\n            if (a2.WasObjectOpen() && !(TWR_ContainerRelocks(a2))) {\n                a3 = 1;\n                return 1;\n            }\n'),
    ('relocked container lock text',
     '        } else if (a2.IsContainer()) {\n            if (a2.WasObjectOpen()) {\n                return;\n            }\n',
     '        } else if (a2.IsContainer()) {\n            if (a2.WasObjectOpen() && !(TWR_ContainerRelocks(a2))) {\n                return;\n            }\n'),
    # --- opened containers that refill say so when pointed at (GetHeroSelectionInfo)
    ('container hover restock',
     '            if (a2.IsGate() || a2.IsContainer()) {\n                sub_103107(a1, a2, a9);\n                return;\n            }\n',
     '            if (a2.IsGate() || a2.IsContainer()) {\n                sub_103107(a1, a2, a9);\n                TWR_ContainerHoverInfo(a2, a9);\n                return;\n            }\n'),
    # --- Concentration: its missile damage bonus is ConcentrationPercent (10) of vanilla (spell setup, also the tooltip)
    ('concentration strength',
     I12 + 'loc1 = sub_53927(a1, a4);\n' + I12 + 'a7.SetMagicEnhanceMissileDamageUpPercent(loc1);\n',
     I12 + 'loc1 = sub_53927(a1, a4) * TWR_Value("ConcentrationPercent", TWR_DEF_CONCENTRATION_PCT) / 100;\n'
     + I12 + 'a7.SetMagicEnhanceMissileDamageUpPercent(loc1);\n'),
    # --- ...and keeps working for its whole duration instead of being used up by the next missile (InitMagicMissile)
    ('concentration lasts',
     I16 + 'loc1 = loc1 * (100 + loc12.GetMagicEnhanceMissileDamageUpPercent()) / 100;\n' + I16 + 'a1.RemovePotionValues(loc5);\n',
     I16 + 'loc1 = loc1 * (100 + loc12.GetMagicEnhanceMissileDamageUpPercent()) / 100;\n'
     + I16 + 'if (TWR_EnhanceLasts(loc12)) {\n' + I16 + '    loc5++;\n' + I16 + '    continue;\n' + I16 + '}\n'
     + I16 + 'a1.RemovePotionValues(loc5);\n'),
    # --- Overpower: OverpowerPercent (10) damage and OverpowerManaPercent (10) more missile mana per level
    #     (vanilla +30% damage, mana +50% shrinking by 10% per level); lasting is TWR_EnhanceLasts above
    ('overpower strength',
     I12 + 'loc1 = (a6 + a3) * 30;\n',
     I12 + 'loc1 = (a6 + a3) * TWR_Value("OverpowerPercent", TWR_DEF_OVERPOWER_PCT);\n'),
    ('overpower mana',
     I12 + 'loc1 = 50 - (a6 + a3) * 10;\n',
     I12 + 'loc1 = (a6 + a3) * TWR_Value("OverpowerManaPercent", TWR_DEF_OVERPOWER_MANA_PCT);\n'),
    # --- Summoning Aura: no longer used up by the next summon (whole duration)
    ('summoning aura lasts',
     I16 + 'loc5 += loc9.GetMagicEnhanceSummonAddLevels();\n' + I16 + 'if (a8) {\n',
     I16 + 'loc5 += loc9.GetMagicEnhanceSummonAddLevels();\n' + I16 + 'if (a8 && TWR_EnhanceLasts(loc9) == 0) {\n'),
    # --- robe tooltip lines (equipment info text)
    ('robe tooltip',
     I12 + 'if (a5.GetType() == 3) {\n' + I16 + 'loc6 = GetQuiverAmmoID(a3);\n',
     I12 + 'TWR_QualityInfo(a4, a5, a7);\n'
     + I12 + 'TWR_RobeInfo(a4, a5, a7);\n'
     + I12 + 'if (a5.GetType() == 3) {\n' + I16 + 'loc6 = GetQuiverAmmoID(a3);\n'),
    # --- booster tooltip: the mod's values (GetMagicPowerUpCardInfoText)
    ('booster tooltip',
     I8 + 'stringW loc3;\n' + I8 + 'loc1 = 0;\n' + I8 + 'for (; loc1 < 5;) {\n'
     + I12 + 'loc2 = sub_53221(a1, a2, a3, loc1);\n' + I12 + 'if (loc2 > 0) {\n'
     + I16 + 'loc3.Format(g9[loc1], loc2);\n' + I16 + 'sub_83279(a8, "<0xFFFFAAFF>", loc3);\n'
     + I12 + '}\n' + I12 + 'loc1++;\n' + I8 + '}\n',
     I8 + 'stringW loc3;\n' + I8 + 'stringW loc4;\n'
     + I8 + 'loc1 = TWR_BoosterInfo(a1, a2, a3, loc3, loc4);\n'
     + I8 + 'if (loc1 >= 1) {\n' + I12 + 'sub_83279(a8, "<0xFFFFAAFF>", loc3);\n' + I8 + '}\n'
     + I8 + 'if (loc1 >= 2) {\n' + I12 + 'sub_83279(a8, "<0xFFFFAAFF>", loc4);\n' + I8 + '}\n'),
    # --- spell tooltip: damage as cast, incl. the staff bonus (GetMagicCardInfoText)
    ('spell tooltip damage',
     I12 + 'sub_83432(a1, a4, loc7, sub_53927(a1, a2), a7);\n',
     I12 + 'loc12 = TWR_StaffSpellBonus(a1, loc6.GetMagicSchool());\n'
     + I12 + 'sub_83432(a1, a4, loc7, TWR_SpellFinal(a1, TWR_AddHundredths(TWR_SpellBaseDamage(a1, sub_53927(a1, a2)), loc12)), a7);\n'
     + I12 + 'if (loc12 > 0) {\n'
     + I16 + 'loc10.Format("Includes +%d.%02d%% from your staff", loc12 / 100, loc12 % 100);\n'
     + I16 + 'sub_83279(a7, "<0xFFFFAAFF>", loc10);\n'
     + I12 + '}\n'
     + I12 + 'if (TWR_SpellFinalInfo(a1, loc10)) {\n'
     + I16 + 'sub_83279(a7, "<0xFFFFD27F>", loc10);\n'
     + I12 + '}\n'
     + I12 + 'if (TWR_SpellCritInfo(a1, loc10)) {\n'
     + I16 + 'sub_83279(a7, "<0xFFFFD27F>", loc10);\n'
     + I12 + '}\n'
     + I12 + 'loc12 = 0;\n'),
    ('spell tooltip summon boost',
     I12 + 'sub_83279(a7, "<0xFFAAFFFF>", loc10);\n' + I12 + 'loc15 = 0;\n',
     I12 + 'sub_83279(a7, "<0xFFAAFFFF>", loc10);\n' + I12 + 'loc15 = 0;\n'
     + I12 + 'loc12 = TWR_SummonBoost(TWR_BoosterCount(a1, a2, 3));\n'
     + I12 + 'if (loc12 > 0) {\n'
     + I16 + 'loc10.Format("Summoned monsters: +%d%% damage and protection", loc12);\n'
     + I16 + 'sub_83279(a7, "<0xFFFFAAFF>", loc10);\n'
     + I12 + '}\n'
     + I12 + 'loc12 = 0;\n'),
    # --- staff tooltip: the staff gets its school's element first (GetMagicClubInfoText)
    ('staff tooltip school',
     I8 + 'sub_83834(a1, a2, a3, a4, a5, a6, a7);\n' + I8 + 'loc6 = a5.GetMagicSchool();\n',
     I8 + 'if (TWR_StaffSchoolInit(a4, a5)) {\n' + I12 + 'sub_7750(a5, a4);\n' + I8 + '}\n'
     + I8 + 'sub_83834(a1, a2, a3, a4, a5, a6, a7);\n' + I8 + 'loc6 = a5.GetMagicSchool();\n'),
    # --- staff tooltip: what its element does for spells and melee (replacing the plain elemental damage line),
    #     which jewels it takes (GetMagicClubInfoText)
    ('staff tooltip',
     I8 + 'loc1.Format("<0xFFAAAAFF>%s %d<*>", g2[4], a5.GetMaxMana());\n' + I8 + 'sub_83164(a7, loc1);\n'
     + I8 + 'loc3 = 0;\n' + I8 + 'for (; loc3 < 8;) {\n'
     + I12 + 'loc4 = sub_6159(a1, a4, a5, loc3, 0, 0, 1);\n' + I12 + 'loc5 = sub_6159(a1, a4, a5, loc3, 100, 0, 1);\n'
     + I12 + 'if (loc5 > 0) {\n' + I16 + 'if (loc3 < 3) {\n'
     + I16 + '    loc2.Format("<0xFFFF8888>%s:  %d-%d<*>", g10[loc3], loc4, loc5);\n' + I16 + '} else {\n'
     + I16 + '    loc2.Format("<0xFFFF88AA>%s:  %d<*>", g10[loc3], loc5);\n' + I16 + '}\n'
     + I16 + 'sub_83164(a7, loc2);\n' + I12 + '}\n' + I12 + 'loc3++;\n' + I8 + '}\n',
     I8 + 'loc1.Format("<0xFFAAAAFF>%s %d<*>", g2[4], a5.GetMaxMana());\n' + I8 + 'sub_83164(a7, loc1);\n'
     + I8 + 'loc3 = 0;\n' + I8 + 'for (; loc3 < 8;) {\n'
     + I12 + 'loc4 = sub_6159(a1, a4, a5, loc3, 0, 0, 1);\n' + I12 + 'loc5 = sub_6159(a1, a4, a5, loc3, 100, 0, 1);\n'
     + I12 + 'if (loc5 > 0 && !(loc3 >= 3 && loc3 == a4.GetWeaponExtraDamageType())) {\n' + I16 + 'if (loc3 < 3) {\n'
     + I16 + '    loc2.Format("<0xFFFF8888>%s:  %d-%d<*>", g10[loc3], loc4, loc5);\n' + I16 + '} else {\n'
     + I16 + '    loc2.Format("<0xFFFF88AA>%s:  %d<*>", g10[loc3], loc5);\n' + I16 + '}\n'
     + I16 + 'sub_83164(a7, loc2);\n' + I12 + '}\n' + I12 + 'loc3++;\n' + I8 + '}\n'
     + I8 + 'if (a4.GetWeaponExtraDamageType() >= 3 && a4.GetWeaponExtraDamageType() < 8) {\n'
     + I12 + 'loc7 = TWR_StaffInfo(a4, sub_6159(a1, a4, a5, a4.GetWeaponExtraDamageType(), 100, 0, 1), loc1, loc2);\n'
     + I12 + 'if (loc7 >= 1) {\n' + I16 + 'sub_83279(a7, "<0xFFFFAAFF>", loc1);\n' + I12 + '}\n'
     + I12 + 'if (loc7 >= 2) {\n' + I16 + 'sub_83279(a7, "<0xFFFFAAFF>", loc2);\n' + I12 + '}\n'
     + I8 + '}\n'),
]


def main():
    path, out_path = sys.argv[1], sys.argv[2]
    with open(path, encoding='latin-1', newline='') as f:
        src = f.read()
    crlf = '\r\n' in src
    s = src.replace('\r\n', '\n')
    bad = []
    for name, old, new in EDITS:
        n = s.count(old)
        if n != 1:
            bad.append(f'{name}: found {n} times')
            continue
        s = s.replace(old, new)
    if bad:
        print('NOT applied:\n  ' + '\n  '.join(bad))
        sys.exit(1)
    if crlf:
        s = s.replace('\n', '\r\n')
    with open(out_path, 'w', encoding='latin-1', newline='') as f:
        f.write(s)
    print(f'applied {len(EDITS)} edits to {path} -> {out_path}')


if __name__ == '__main__':
    main()
