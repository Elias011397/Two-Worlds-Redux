// TWR overlay for Two Worlds v1.7 (Steam, ITW exe): a d3d9.dll stand-in that forwards everything to the system
// d3d9.dll and adds the mod's engine-side features.
//
//   Spell pages: the hero's spell slot list grows to Pages x 3 records; records 0..2 are the page on show (the only
//   ones the engine lets you cast, see exe-spellpages-notes.txt). Left/Right arrow keys or LT/RT (gamepad) on the
//   magic tab of the hero screen rotate the list by one page. The page number is kept in the list's grow-by field
//   (+0x5B4), which the game saves and loads with the list. Exe loop patches (tools/patch_spellpages.py) keep the
//   engine from walking hidden pages.
//   Slide: the panel area of the last frame before a flip and of each new frame are copied from the back buffer
//   and drawn sliding past each other for AnimationMs.
//
// Settings: Mods\TWRespawn.ini [SpellPages]. Log: Mods\TWROverlay.log.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3d9.h>
#include <stdio.h>
#include <string.h>
#include <stdarg.h>

typedef unsigned char u8;

// ---------------------------------------------------------------- forwarding to the real d3d9.dll
static HMODULE g_real;
static FARPROC g_fn[17];
static const char* const g_names[17] = {
    "D3DPERF_BeginEvent", "D3DPERF_EndEvent", "D3DPERF_GetStatus", "D3DPERF_QueryRepeatFrame",
    "D3DPERF_SetMarker", "D3DPERF_SetOptions", "D3DPERF_SetRegion", "DebugSetLevel", "DebugSetMute",
    "Direct3D9EnableMaximizedWindowedModeShim", "Direct3DCreate9", "Direct3DCreate9Ex",
    "Direct3DCreate9On12", "Direct3DCreate9On12Ex", "Direct3DShaderValidatorCreate9", "PSGPError",
    "PSGPSampleTexture"};

#define THUNK(i, name) extern "C" __declspec(naked) void T_##name() { __asm { jmp dword ptr [g_fn + i * 4] } }
THUNK(0, D3DPERF_BeginEvent)
THUNK(1, D3DPERF_EndEvent)
THUNK(2, D3DPERF_GetStatus)
THUNK(3, D3DPERF_QueryRepeatFrame)
THUNK(4, D3DPERF_SetMarker)
THUNK(5, D3DPERF_SetOptions)
THUNK(6, D3DPERF_SetRegion)
THUNK(7, DebugSetLevel)
THUNK(8, DebugSetMute)
THUNK(9, Direct3D9EnableMaximizedWindowedModeShim)
THUNK(11, Direct3DCreate9Ex)
THUNK(12, Direct3DCreate9On12)
THUNK(13, Direct3DCreate9On12Ex)
THUNK(14, Direct3DShaderValidatorCreate9)
THUNK(15, PSGPError)
THUNK(16, PSGPSampleTexture)

// ---------------------------------------------------------------- settings and log
static char g_ini[MAX_PATH], g_logPath[MAX_PATH];
static int g_triggerPages = 1;
static int g_pagesOn = 1, g_pages = 25, g_animMs = 250, g_showPage = 1, g_labelX = 50, g_labelY = 93;

static void Log(const char* fmt, ...)
{
    FILE* f = fopen(g_logPath, "a");
    if (!f) return;
    SYSTEMTIME t;
    GetLocalTime(&t);
    fprintf(f, "%02d:%02d:%02d ", t.wHour, t.wMinute, t.wSecond);
    va_list a;
    va_start(a, fmt);
    vfprintf(f, fmt, a);
    va_end(a);
    fputc('\n', f);
    fclose(f);
}

static void LoadSettings()
{
    char dir[MAX_PATH];
    GetModuleFileNameA(NULL, dir, MAX_PATH);
    char* s = strrchr(dir, '\\');
    if (s) *s = 0;
    sprintf(g_ini, "%s\\Mods\\TWRespawn.ini", dir);
    sprintf(g_logPath, "%s\\Mods\\TWROverlay.log", dir);
    g_pagesOn = GetPrivateProfileIntA("SpellPages", "Enabled", 1, g_ini);
    g_pages = GetPrivateProfileIntA("SpellPages", "Pages", 25, g_ini);
    if (g_pages < 2) g_pages = 2;
    if (g_pages > 100) g_pages = 100;
    g_animMs = GetPrivateProfileIntA("SpellPages", "AnimationMs", 250, g_ini);
    g_showPage = GetPrivateProfileIntA("SpellPages", "ShowPageNumber", 1, g_ini);
    g_labelX = GetPrivateProfileIntA("SpellPages", "LabelX", 50, g_ini);
    g_labelY = GetPrivateProfileIntA("SpellPages", "LabelY", 93, g_ini);
    g_triggerPages = GetPrivateProfileIntA("HeroScreenPad", "TriggerPages", 1, g_ini);
}

// ---------------------------------------------------------------- game addresses (TwoWorlds.exe v1.7)
enum : DWORD {
    G_NETGAME = 0xA8FD70,
    G_KEY = 0xAA8328,
    G_KEYREPEAT = 0xAA8334,
    G_HOTKEYMENU = 0xAB70A0,
    F_TOPDIALOG = 0x43CB10,      // () -> top modal dialog or 0 (keeps esi); used the same way at 0x5ED670
    G_PADUI1 = 0xAA865C, G_PADUI2 = 0xA5EE64,   // both set = gamepad interface
    VT_HERODLG = 0x9D5554,       // CHeroDialog
    VT_MAGICSLOTS = 0x9D5064,    // CHeroMagicSlotsControl
    F_FINDCONTROL = 0x5F0540,
    F_GETHERO = 0x46EDB0,        // () -> hero unit in eax
    F_RESIZE = 0x573D00,         // eax = grow (-1 keep); stdcall (array, count)
    F_VALIDATE = 0x58BAD0,       // esi = unit: unequip cards/boosters whose requirements are not met
    F_DLGSOUND = 0x5F1430,       // stdcall (dlg, index into the inventory sound lists)
    SND_CARD = 0x24,             // INTERFACE_ActionMagicCard (placing a card on a slot)
    HOOK_KEY = 0x61B918, KEY_REPEAT = 0x61BE09, KEY_HANDLED = 0x61B82B, KEY_CONT = 0x61B924,
    HOOK_PAD = 0x61EE10, PAD_CONT = 0x61EE18,
    PAD_LB = 8, PAD_RB = 9, PAD_LT = 0xE, PAD_RT = 0xF,   // pad button indices (D-pad 0..3, B 0xB)
    F_SCREENPAD = 0x61F3A0,      // eax = hero dialog; stdcall (idx): the current screen's own pad handling
    VT_QUESTSMAP = 0x9D5294,     // CQuestsMapControl (type 0xB): zoom [+0x17C], min [+0x180], max [+0x184]
    F_MAPZOOMIN = 0x6134C0,      // ecx = map (what the mouse wheel and the right stick button call)
    F_MAPZOOMOUT = 0x613380,     // esi = map
};
static const u8 ORIG_KEY[12] = {0x39, 0x2D, 0x34, 0x83, 0xAA, 0x00, 0x0F, 0x85, 0xE5, 0x04, 0x00, 0x00};
static const u8 ORIG_PAD[8] = {0x56, 0x8B, 0x74, 0x24, 0x08, 0x83, 0xFE, 0x05};

static u8* GetHero()
{
    u8* h;
    __asm {
        mov eax, F_GETHERO
        call eax
        mov h, eax
    }
    return h;
}

static void ResizeSlots(u8* arr, int count)
{
    __asm {
        push count
        push arr
        or eax, -1
        mov ecx, F_RESIZE
        call ecx
    }
}

static void Validate(u8* hero)
{
    __asm {
        pushad
        mov esi, hero
        mov eax, F_VALIDATE
        call eax
        popad
    }
}

static void DlgSound(u8* dlg, int idx)
{
    __asm {
        push idx
        push dlg
        mov eax, F_DLGSOUND
        call eax
    }
}

static void RefreshControl(u8* ctrl)
{
    __asm {
        mov ecx, ctrl
        mov eax, [ecx]
        call dword ptr [eax + 0x40]
    }
}

// The dialog's own lookup (0x5F0540: edi = control list at dlg+0xE4, one stack arg = control type, ret 4), the way
// the game finds its spell slots control (type 8).
static u8* FindControlType(u8* dlg, int kind)
{
    u8* list = dlg + 0xE4;
    u8* c;
    __asm {
        push edi
        mov edi, list
        push kind
        mov eax, F_FINDCONTROL
        call eax
        mov c, eax
        pop edi
    }
    return c;
}

static u8* FindMagicControl(u8* dlg) { return FindControlType(dlg, 8); }

static void LogControls(u8* dlg)
{
    u8* list = dlg + 0xE4;
    u8** items = *(u8***)(list + 0xC);
    int n = *(int*)(list + 0x10);
    Log("hero screen %p tab %d: %d controls at +0xE4", dlg, *(int*)(dlg + 0x150), n);
    for (int i = 0; items && i < n && i < 32; i++)
        Log("  control %d: %p vtable %08lx", i, items[i], items[i] ? *(DWORD*)items[i] : 0);
}

// ---------------------------------------------------------------- spell pages
static volatile LONG g_flipPending;     // direction of the last flip, read by the next Present
static int g_flipDir;

static int CurrentPage(u8* hero, int* pages)
{
    int count = *(int*)(hero + 0x5AC);
    *pages = count / 3;
    int g = *(int*)(hero + 0x5B4);
    return (g >= 1 && g <= *pages) ? g - 1 : 0;
}

// ---------------------------------------------------------------- page label: the game's own text controls
// Dialogs.rc gives the magic inventory two empty CTEXTs, IDC_LABEL1 (page number) and IDC_LEVELTEX_AREA (how to
// turn the page), placed by GameInterface(X).dat in the style of the "Boosters" label (style 145) in the brown
// area under the centre spell. Their text is set here the way the hero screen sets the magic school name
// (0x60B9B4): find the control by id through the dialog window ([dlg+4] vt+0x124), make a game string
// (0x798980) and hand it to the control (vt+0x124).
enum : DWORD {
    ID_PAGELABEL = 2041,         // IDC_LABEL1
    ID_PAGEHINT = 1489,          // IDC_LEVELTEX_AREA
    ID_BOOSTERS = 1222,          // IDC_MAGIC_BOOSTERS (a CTEXT of the same class)
    ID_SCHOOLNAME = 1178,        // IDC_MAGICSCHOOL_NAME (the game's own SetText target)
    ID_BOOSTER0 = 2780, ID_BOOSTER4 = 2784, ID_CENTRESPELL = 2821,
    F_MAKESTRING = 0x798980,     // stdcall (String* out, const char* text)
    RDATA_LO = 0x975000, RDATA_HI = 0xA27000,
};

static bool IsGameVtable(const void* p)
{
    if (!p || IsBadReadPtr(p, 4)) return false;
    DWORD vt = *(const DWORD*)p;
    return vt >= RDATA_LO && vt < RDATA_HI;
}

// The magic inventory panel (control type 9, vtable 0x9D511C) finds its cards as [[panel+4]+4]->vt[0x124](id)
// (0x5F2470); the page label lives in that panel, so it is looked up the same way.
static u8* PanelWindow(u8* dlg, bool log)
{
    u8* inv = FindControlType(dlg, 9);
    u8* parent = IsGameVtable(inv) ? *(u8**)(inv + 4) : 0;
    u8* win = IsGameVtable(parent) ? *(u8**)(parent + 4) : 0;
    if (log)
        Log("magic tab %p: inventory panel %p (vtable %08lx), parent %p (vtable %08lx), window %p (vtable %08lx)", dlg,
            inv, IsGameVtable(inv) ? *(DWORD*)inv : 0, parent, IsGameVtable(parent) ? *(DWORD*)parent : 0, win,
            IsGameVtable(win) ? *(DWORD*)win : 0);
    return IsGameVtable(win) ? win : 0;
}

static u8* FindById(u8* win, int id)
{
    if (!win) return 0;
    u8* c;
    __asm {
        mov ecx, win
        mov eax, [ecx]
        push id
        call dword ptr [eax + 0x124]
        mov c, eax
    }
    return IsGameVtable(c) ? c : 0;
}

static bool SetGameText(u8* ctrl, const char* text)
{
    u8* str = 0;
    u8** pstr = &str;
    __asm {
        push text
        push pstr
        mov eax, F_MAKESTRING
        call eax
    }
    if (!str) return false;
    __asm {
        mov ecx, ctrl
        mov eax, [ecx]
        push pstr
        call dword ptr [eax + 0x124]
    }
    if (*(int*)(str + 4) > 1) --*(int*)(str + 4);    // drop ours; the control keeps its own reference
    return true;
}

static int CurrentPage(u8* hero, int* pages);
static u8* g_lblDlg;
static u8 *g_lblCtrl, *g_hintCtrl;
static int g_lblPage = -1, g_lblPages = -1, g_hintPadShown = -1;
static bool g_nativeLabel;           // the game draws the page label: the overlay does not

static void LogRect(const char* what, u8* c)
{
    if (!c) {
        Log("  %s: not found", what);
        return;
    }
    RECT r = *(RECT*)(c + 0x20);
    Log("  %s: %p vtable %08lx rect (%ld,%ld)-(%ld,%ld)", what, c, *(DWORD*)c, r.left, r.top, r.right, r.bottom);
}

static void NativeLabels(u8* dlg)
{
    if (!g_pagesOn || !g_showPage || *(int*)(dlg + 0x150) != 2) return;
    bool first = g_lblDlg != dlg;
    u8* win = PanelWindow(dlg, first);
    u8* boosters = FindById(win, ID_BOOSTERS);
    u8* page = FindById(win, ID_PAGELABEL);
    u8* hint = FindById(win, ID_PAGEHINT);
    if (first) {
        g_lblDlg = dlg;
        g_lblCtrl = g_hintCtrl = 0;
        LogRect("Boosters label", boosters);
        LogRect("school name", FindById(win, ID_SCHOOLNAME));
        LogRect("booster 1", FindById(win, ID_BOOSTER0));
        LogRect("booster 5", FindById(win, ID_BOOSTER4));
        LogRect("centre spell", FindById(win, ID_CENTRESPELL));
        LogRect("page label", page);
        LogRect("page hint", hint);
        LogRect("spell slots", FindMagicControl(dlg));
    }
    if (!boosters) return;
    DWORD vt = *(DWORD*)boosters;
    if (page && *(DWORD*)page != vt) page = 0;   // only a text control of the same class as "Boosters"
    if (hint && *(DWORD*)hint != vt) hint = 0;
    g_nativeLabel = page != 0;
    if (*(int*)G_NETGAME) return;
    u8* hero = GetHero();
    if (!hero) return;
    int pages, p = CurrentPage(hero, &pages);
    if (pages < g_pages) pages = g_pages;        // list not grown yet (no flip in this save): page 1 of Pages
    if (page && (page != g_lblCtrl || p != g_lblPage || pages != g_lblPages)) {
        char s[48];
        sprintf(s, "Page %d / %d", p + 1, pages);
        if (SetGameText(page, s)) {
            g_lblCtrl = page;
            g_lblPage = p;
            g_lblPages = pages;
        }
    }
    int pad = (*(int*)G_PADUI1 && *(int*)G_PADUI2) ? 1 : 0;
    if (hint && (hint != g_hintCtrl || pad != g_hintPadShown)) {
        if (SetGameText(hint, pad ? "LT / RT: turn page" : "Arrow keys: turn page")) {
            g_hintCtrl = hint;
            g_hintPadShown = pad;
        }
    }
}

static void SafeNativeLabels(u8* dlg)
{
    static bool broken;
    if (broken) return;
    __try {
        NativeLabels(dlg);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        broken = true;
        g_nativeLabel = false;
        Log("page label stopped after an exception (code %08lx)", GetExceptionCode());
    }
}

static int Flip(u8* dlg, int dir)
{
    if (*(int*)G_NETGAME) return 0;                    // single player only (peers would get a 75-slot hero)
    u8* hero = GetHero();
    if (!hero) return 0;
    int want = g_pages * 3;
    int count = *(int*)(hero + 0x5AC);
    if (count < want) {
        ResizeSlots(hero + 0x5A4, want);
        int now = *(int*)(hero + 0x5AC);
        Log("spell pages: slot list %d -> %d records", count, now);
        count = now;
    }
    if (count < 6 || count % 3) return 1;
    u8* recs = *(u8**)(hero + 0x5A8);
    if (!recs) return 1;
    const int REC = 0x28, PAGE = 3 * REC;
    u8 tmp[PAGE];
    if (dir > 0) {               // next page: records 3.. move to the front, the shown page goes to the back
        memcpy(tmp, recs, PAGE);
        memmove(recs, recs + PAGE, (count - 3) * REC);
        memcpy(recs + (count - 3) * REC, tmp, PAGE);
    } else {
        memcpy(tmp, recs + (count - 3) * REC, PAGE);
        memmove(recs + PAGE, recs, (count - 3) * REC);
        memcpy(recs, tmp, PAGE);
    }
    int pages, p = CurrentPage(hero, &pages);
    p = (p + dir + pages) % pages;
    *(int*)(hero + 0x5B4) = p + 1;
    Validate(hero);
    u8* ctrl = FindMagicControl(dlg);
    if (ctrl) RefreshControl(ctrl);
    DlgSound(dlg, SND_CARD);
    g_flipDir = dir;
    InterlockedExchange(&g_flipPending, 1);
    SafeNativeLabels(dlg);
    return 1;
}

extern "C" int __cdecl OnHeroKey(u8* dlg)
{
    if (!g_pagesOn || *(int*)(dlg + 0x150) != 2) return 0;
    int key = *(int*)G_KEY;
    if (key == 0xCB) return Flip(dlg, -1);
    if (key == 0xCD) return Flip(dlg, +1);
    return 0;
}

// Hero screen gamepad: the game gives LB and LT "previous screen", RB and RT "next screen" (0x61EEBF). With
// [HeroScreenPad] TriggerPages the bumpers keep switching screens and the triggers get their own jobs: turn the
// spell page on the magic tab, zoom the map (RT in, LT out) on the map tab, and on the other screens only what the
// screen itself does with them (0x61F3A0). While the hotkey menu is open the game's own handling stays (LT adds
// the selected card to the hotkey).
static void CallScreenPad(u8* dlg, int idx)
{
    __asm {
        push idx
        mov eax, dlg
        mov ecx, F_SCREENPAD
        call ecx
    }
}

static void MapZoom(u8* map, int zoomIn)
{
    float cur = *(float*)(map + 0x17C), lo = *(float*)(map + 0x180), hi = *(float*)(map + 0x184);
    if (zoomIn ? !(cur < hi) : !(cur > lo)) return;
    __asm {
        pushad
        mov ecx, map
        mov esi, map
        mov eax, F_MAPZOOMOUT
        cmp zoomIn, 0
        je zoom
        mov eax, F_MAPZOOMIN
    zoom:
        call eax
        popad
    }
}

extern "C" int __cdecl OnHeroPad(u8* dlg, int idx)
{
    if (!g_triggerPages) return 0;
    u8* hk = *(u8**)G_HOTKEYMENU;
    if (hk && *(int*)(hk + 0x190)) return 0;
    int dir = idx == PAD_LT ? -1 : +1;
    if (*(int*)(dlg + 0x150) == 2) {
        if (g_pagesOn) Flip(dlg, dir);
        return 1;
    }
    u8* map = FindControlType(dlg, 0xB);            // CQuestsMapControl: only there on the map screen
    if (map && *(DWORD*)map == VT_QUESTSMAP) {
        MapZoom(map, dir > 0);
        return 1;
    }
    CallScreenPad(dlg, idx);
    return 1;
}

// CHeroDialog::WndProc, at the key-down branch: esi = dialog, ebp = 0
extern "C" __declspec(naked) void KeyStub()
{
    __asm {
        cmp dword ptr ds:[G_KEYREPEAT], ebp
        jne repeat_
        pushad
        push esi
        call OnHeroKey
        add esp, 4
        mov [esp + 28], eax
        popad
        test eax, eax
        jnz handled
        push KEY_CONT
        ret
    repeat_:
        push KEY_REPEAT
        ret
    handled:
        push KEY_HANDLED
        ret
    }
}

// CHeroDialog::OnPadButtonDown(idx), thiscall
extern "C" __declspec(naked) void PadStub()
{
    __asm {
        mov eax, [esp + 4]
        cmp eax, PAD_LT
        je check
        cmp eax, PAD_RT
        jne orig
    check:
        pushad
        push eax
        push ecx
        call OnHeroPad
        add esp, 8
        mov [esp + 28], eax
        popad
        test eax, eax
        jz orig
        mov eax, 1
        ret 4
    orig:
        push esi
        mov esi, [esp + 8]
        cmp esi, 5
        push PAD_CONT
        ret
    }
}

// The hero screen is tracked through its own vtable: every message it gets (mouse moves, keys, timers) records
// it, its destructor forgets it.
static u8* volatile g_heroDlg;
static DWORD g_heroSeen;
typedef int(__fastcall* HeroWndProcFn)(u8*, void*, int, int, int);
typedef void*(__fastcall* HeroDtorFn)(u8*, void*, int);
static HeroWndProcFn g_heroWndProc;
static HeroDtorFn g_heroDtor;

static IDirect3DDevice9* g_dev;
static void* g_hkPresent;
static void RehookPresent(void* dev);
static void CheckPresentHook()
{
    __try {
        u8* r = *(u8**)0xAB4460;                 // renderer; [+0x7EC] = the device it presents with (0x7EADA9)
        void* dev = r ? *(void**)(r + 0x7EC) : 0;
        void* slot = dev ? (*(void***)dev)[17] : 0;
        HMODULE m = 0;
        char name[MAX_PATH] = "?";
        if (slot && GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                                       (LPCSTR)slot, &m))
            GetModuleFileNameA(m, name, MAX_PATH);
        Log("present check: game device %p, hooked device %p, its Present %p (%s), overlay Present %p", dev, g_dev, slot,
            name, g_hkPresent);
        // Present was put back to the system d3d9.dll's own (the device vtable was rebuilt): hook it again. Only then:
        // another program's hook may already call ours, and chaining to it would loop.
        if (dev && slot != g_hkPresent && m && m == g_real) {
            RehookPresent(dev);
            Log("present check: hooked again");
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        Log("present check failed");
    }
}

static int __fastcall HkHeroWndProc(u8* self, void*, int msg, int wp, int lp)
{
    if (g_heroDlg != self) {
        Log("hero screen open (%p)", self);
        CheckPresentHook();
    }
    g_heroDlg = self;
    g_heroSeen = GetTickCount();
    int r = g_heroWndProc(self, 0, msg, wp, lp);
    if (g_heroDlg == self) SafeNativeLabels(self);   // not after the message closed the screen
    return r;
}

static void* __fastcall HkHeroDtor(u8* self, void*, int flags)
{
    if (g_heroDlg == self) {
        g_heroDlg = 0;
        Log("hero screen closed");
    }
    return g_heroDtor(self, 0, flags);
}

static bool PatchJmp(DWORD at, void* to, const u8* expect, int len)
{
    u8* p = (u8*)at;
    if (IsBadReadPtr(p, len) || memcmp(p, expect, len)) return false;
    DWORD old;
    if (!VirtualProtect(p, len, PAGE_EXECUTE_READWRITE, &old)) return false;
    p[0] = 0xE9;
    *(DWORD*)(p + 1) = (DWORD)to - (at + 5);
    for (int i = 5; i < len; i++) p[i] = 0x90;
    VirtualProtect(p, len, old, &old);
    FlushInstructionCache(GetCurrentProcess(), p, len);
    return true;
}

static void InstallGameHooks()
{
    if (!g_pagesOn && !g_triggerPages) return;
    bool k = PatchJmp(HOOK_KEY, (void*)KeyStub, ORIG_KEY, sizeof ORIG_KEY);
    bool p = PatchJmp(HOOK_PAD, (void*)PadStub, ORIG_PAD, sizeof ORIG_PAD);
    Log("spell pages: %d pages, key hook %s, pad hook %s", g_pages, k ? "ok" : "FAILED (unknown exe)",
        p ? "ok" : "FAILED (unknown exe)");
    if (k || p) {
        void** vt = (void**)VT_HERODLG;
        if (vt[0] == (void*)0x61B460 && vt[70] == (void*)0x61B7E0) {
            DWORD old;
            VirtualProtect(vt, 71 * 4, PAGE_READWRITE, &old);
            g_heroDtor = (HeroDtorFn)vt[0];
            vt[0] = (void*)HkHeroDtor;
            g_heroWndProc = (HeroWndProcFn)vt[70];
            vt[70] = (void*)HkHeroWndProc;
            VirtualProtect(vt, 71 * 4, old, &old);
        } else
            Log("hero screen vtable not as expected: no page label or slide");
    }
    if (!k && !p) g_pagesOn = 0;
    if (!p) g_triggerPages = 0;
}

// ---------------------------------------------------------------- drawing
typedef HRESULT(STDMETHODCALLTYPE* PresentFn)(IDirect3DDevice9*, const RECT*, const RECT*, HWND, const RGNDATA*);
typedef HRESULT(STDMETHODCALLTYPE* ResetFn)(IDirect3DDevice9*, D3DPRESENT_PARAMETERS*);
typedef HRESULT(STDMETHODCALLTYPE* CreateDeviceFn)(IDirect3D9*, UINT, D3DDEVTYPE, HWND, DWORD,
                                                    D3DPRESENT_PARAMETERS*, IDirect3DDevice9**);
static PresentFn g_present;
static ResetFn g_reset;
static CreateDeviceFn g_createDevice;
static bool g_broken;

struct Snap {
    IDirect3DTexture9* tex;
    IDirect3DSurface9* surf;
};
static Snap g_last, g_old, g_new;
static int g_snapW, g_snapH;
static D3DFORMAT g_snapFmt;
static bool g_haveLast;
static bool g_animOn;
static DWORD g_animStart;
static int g_animDir;
static IDirect3DStateBlock9* g_sb;
static IDirect3DTexture9* g_label;
static int g_labelW, g_labelH, g_labelPage = -1, g_labelPages, g_labelPx;
static IDirect3DTexture9* g_hint;
static int g_hintW, g_hintH, g_hintPad = -1, g_hintPx;
static bool g_loggedPanel;

static void FreeSnap(Snap& s)
{
    if (s.surf) s.surf->Release();
    if (s.tex) s.tex->Release();
    s.surf = 0;
    s.tex = 0;
}

static void FreeDefaultPool()
{
    FreeSnap(g_last);
    FreeSnap(g_old);
    FreeSnap(g_new);
    g_snapW = g_snapH = 0;
    g_haveLast = false;
    g_animOn = false;
    if (g_sb) g_sb->Release();
    g_sb = 0;
}

static bool MakeSnap(IDirect3DDevice9* dev, Snap& s, int w, int h, D3DFORMAT f)
{
    if (FAILED(dev->CreateTexture(w, h, 1, D3DUSAGE_RENDERTARGET, f, D3DPOOL_DEFAULT, &s.tex, 0))) return false;
    s.tex->GetSurfaceLevel(0, &s.surf);
    return true;
}

static IDirect3DTexture9* MakeLabel(IDirect3DDevice9* dev, const wchar_t* text, int px, int* ow, int* oh,
                                    const wchar_t* face = L"Georgia", int weight = FW_BOLD)
{
    HDC dc = CreateCompatibleDC(0);
    HFONT font = CreateFontW(-px, 0, 0, 0, weight, 0, 0, 0, DEFAULT_CHARSET, 0, 0, ANTIALIASED_QUALITY, 0, face);
    HGDIOBJ of = SelectObject(dc, font);
    SIZE sz;
    GetTextExtentPoint32W(dc, text, (int)wcslen(text), &sz);
    int w = sz.cx + 8, h = sz.cy + 4;
    BITMAPINFO bi = {};
    bi.bmiHeader.biSize = sizeof bi.bmiHeader;
    bi.bmiHeader.biWidth = w;
    bi.bmiHeader.biHeight = -h;
    bi.bmiHeader.biPlanes = 1;
    bi.bmiHeader.biBitCount = 32;
    void* bits = 0;
    HBITMAP bmp = CreateDIBSection(dc, &bi, DIB_RGB_COLORS, &bits, 0, 0);
    HGDIOBJ ob = SelectObject(dc, bmp);
    memset(bits, 0, w * h * 4);
    SetBkMode(dc, TRANSPARENT);
    SetTextColor(dc, RGB(255, 255, 255));
    TextOutW(dc, 4, 2, text, (int)wcslen(text));
    GdiFlush();
    IDirect3DTexture9* tex = 0;
    if (SUCCEEDED(dev->CreateTexture(w, h, 1, 0, D3DFMT_A8R8G8B8, D3DPOOL_MANAGED, &tex, 0))) {
        D3DLOCKED_RECT lr;
        if (SUCCEEDED(tex->LockRect(0, &lr, 0, 0))) {
            for (int y = 0; y < h; y++) {
                DWORD* src = (DWORD*)bits + y * w;
                DWORD* dst = (DWORD*)((u8*)lr.pBits + y * lr.Pitch);
                for (int x = 0; x < w; x++) {
                    DWORD a = src[x] & 0xFF;
                    dst[x] = (a << 24) | 0xFFFFFF;
                }
            }
            tex->UnlockRect(0);
        }
    }
    SelectObject(dc, ob);
    SelectObject(dc, of);
    DeleteObject(bmp);
    DeleteObject(font);
    DeleteDC(dc);
    *ow = w;
    *oh = h;
    return tex;
}

struct Vtx {
    float x, y, z, rhw;
    DWORD c;
    float u, v;
};

static void Quad(IDirect3DDevice9* dev, IDirect3DBaseTexture9* tex, float x, float y, float w, float h, DWORD c)
{
    x -= 0.5f;
    y -= 0.5f;
    Vtx v[4] = {{x, y, 0, 1, c, 0, 0}, {x + w, y, 0, 1, c, 1, 0}, {x, y + h, 0, 1, c, 0, 1}, {x + w, y + h, 0, 1, c, 1, 1}};
    dev->SetTexture(0, tex);
    dev->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP, 2, v, sizeof(Vtx));
}

static u8* TopDialog()
{
    u8* d;
    __asm {
        mov eax, F_TOPDIALOG
        call eax
        mov d, eax
    }
    return d;
}

// The hero screen on its magic tab: the dialog, its spell slots control and that control's screen rectangle
// (controls keep their rect at +0x20: the dialog's hit test PtInRect(child+0x20) at 0x5EF1FC).
static bool FindPanel(u8** pdlg, u8** pctrl, RECT* rc)
{
    u8* d = g_heroDlg;
    if (!d) return false;
    if (*(DWORD*)d != VT_HERODLG || *(int*)(d + 0x150) != 2) {
        static u8* logged;
        static int loggedTab = -1;
        if (*(DWORD*)d != VT_HERODLG && logged != d) {
            logged = d;
            Log("present: hero screen %p has vtable %08lx", d, *(DWORD*)d);
        } else if (*(DWORD*)d == VT_HERODLG && loggedTab != *(int*)(d + 0x150)) {
            loggedTab = *(int*)(d + 0x150);
            Log("present: hero screen on tab %d", loggedTab);
        }
        return false;
    }
    u8* c = FindMagicControl(d);
    if (!c) {
        static u8* logged;
        if (logged != d) {
            logged = d;
            LogControls(d);
        }
        return false;
    }
    *pdlg = d;
    *pctrl = c;
    *rc = *(RECT*)(c + 0x20);
    return true;
}

static void SetupStates(IDirect3DDevice9* dev, const D3DSURFACE_DESC& bd, const RECT& clip)
{
    D3DVIEWPORT9 vp = {0, 0, bd.Width, bd.Height, 0.0f, 1.0f};
    dev->SetViewport(&vp);
    dev->SetVertexShader(0);
    dev->SetPixelShader(0);
    dev->SetFVF(D3DFVF_XYZRHW | D3DFVF_DIFFUSE | D3DFVF_TEX1);
    dev->SetRenderState(D3DRS_ZENABLE, FALSE);
    dev->SetRenderState(D3DRS_ZWRITEENABLE, FALSE);
    dev->SetRenderState(D3DRS_LIGHTING, FALSE);
    dev->SetRenderState(D3DRS_CULLMODE, D3DCULL_NONE);
    dev->SetRenderState(D3DRS_FOGENABLE, FALSE);
    dev->SetRenderState(D3DRS_ALPHATESTENABLE, FALSE);
    dev->SetRenderState(D3DRS_STENCILENABLE, FALSE);
    dev->SetRenderState(D3DRS_COLORWRITEENABLE, 0xF);
    dev->SetRenderState(D3DRS_SRGBWRITEENABLE, FALSE);
    dev->SetRenderState(D3DRS_SRCBLEND, D3DBLEND_SRCALPHA);
    dev->SetRenderState(D3DRS_DESTBLEND, D3DBLEND_INVSRCALPHA);
    dev->SetRenderState(D3DRS_BLENDOP, D3DBLENDOP_ADD);
    dev->SetRenderState(D3DRS_SCISSORTESTENABLE, TRUE);
    dev->SetScissorRect(&clip);
    dev->SetTextureStageState(0, D3DTSS_COLOROP, D3DTOP_MODULATE);
    dev->SetTextureStageState(0, D3DTSS_COLORARG1, D3DTA_TEXTURE);
    dev->SetTextureStageState(0, D3DTSS_COLORARG2, D3DTA_DIFFUSE);
    dev->SetTextureStageState(0, D3DTSS_ALPHAOP, D3DTOP_MODULATE);
    dev->SetTextureStageState(0, D3DTSS_ALPHAARG1, D3DTA_TEXTURE);
    dev->SetTextureStageState(0, D3DTSS_ALPHAARG2, D3DTA_DIFFUSE);
    dev->SetTextureStageState(0, D3DTSS_TEXCOORDINDEX, 0);
    dev->SetTextureStageState(0, D3DTSS_TEXTURETRANSFORMFLAGS, D3DTTFF_DISABLE);
    dev->SetTextureStageState(1, D3DTSS_COLOROP, D3DTOP_DISABLE);
    dev->SetTextureStageState(1, D3DTSS_ALPHAOP, D3DTOP_DISABLE);
    dev->SetSamplerState(0, D3DSAMP_MINFILTER, D3DTEXF_LINEAR);
    dev->SetSamplerState(0, D3DSAMP_MAGFILTER, D3DTEXF_LINEAR);
    dev->SetSamplerState(0, D3DSAMP_MIPFILTER, D3DTEXF_NONE);
    dev->SetSamplerState(0, D3DSAMP_ADDRESSU, D3DTADDRESS_CLAMP);
    dev->SetSamplerState(0, D3DSAMP_ADDRESSV, D3DTADDRESS_CLAMP);
    dev->SetSamplerState(0, D3DSAMP_SRGBTEXTURE, 0);
}

static void Frame(IDirect3DDevice9* dev)
{
    if (!g_pagesOn) return;
    u8 *dlg, *ctrl;
    RECT rc;
    bool vis = FindPanel(&dlg, &ctrl, &rc);
    LONG flipped = InterlockedExchange(&g_flipPending, 0);
    if (!vis) {
        g_animOn = false;
        g_haveLast = false;
        return;
    }
    IDirect3DSurface9* bb = 0;
    if (FAILED(dev->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &bb)) || !bb) {
        static bool logged;
        if (!logged) {
            logged = true;
            Log("present: no back buffer");
        }
        return;
    }
    D3DSURFACE_DESC bd;
    bb->GetDesc(&bd);
    if (!g_loggedPanel) {
        g_loggedPanel = true;
        int* c = (int*)ctrl;
        Log("panel: back buffer %ux%u fmt %d; control %p rect (%ld,%ld)-(%ld,%ld); ctrl+0x10..0x4c: %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d",
            bd.Width, bd.Height, bd.Format, ctrl, rc.left, rc.top, rc.right, rc.bottom, c[4], c[5], c[6], c[7], c[8],
            c[9], c[10], c[11], c[12], c[13], c[14], c[15], c[16], c[17], c[18], c[19]);
    }
    if (rc.left < 0) rc.left = 0;
    if (rc.top < 0) rc.top = 0;
    if (rc.right > (LONG)bd.Width) rc.right = bd.Width;
    if (rc.bottom > (LONG)bd.Height) rc.bottom = bd.Height;
    int w = rc.right - rc.left, h = rc.bottom - rc.top;
    bool rectOk = w >= 32 && h >= 32;

    u8* hero = GetHero();
    int pages = 0, page = hero ? CurrentPage(hero, &pages) : 0;

    if (!g_sb && FAILED(dev->CreateStateBlock(D3DSBT_ALL, &g_sb))) g_sb = 0;
    if (rectOk && g_animMs > 0 && (w != g_snapW || h != g_snapH || bd.Format != g_snapFmt)) {
        FreeSnap(g_last);
        FreeSnap(g_old);
        FreeSnap(g_new);
        g_haveLast = false;
        g_animOn = false;
        if (MakeSnap(dev, g_last, w, h, bd.Format) && MakeSnap(dev, g_old, w, h, bd.Format) &&
            MakeSnap(dev, g_new, w, h, bd.Format)) {
            g_snapW = w;
            g_snapH = h;
            g_snapFmt = bd.Format;
        } else {
            FreeSnap(g_last);
            FreeSnap(g_old);
            FreeSnap(g_new);
            g_snapW = g_snapH = 0;
            Log("could not create snapshot textures %dx%d", w, h);
        }
    }
    bool canAnim = rectOk && g_snapW && g_animMs > 0;
    if (flipped && canAnim && g_haveLast) {
        Snap t = g_old;
        if (g_animOn) { g_old = g_new; g_new = t; }
        else { g_old = g_last; g_last = t; }
        g_animOn = true;
        g_animStart = GetTickCount();
        g_animDir = g_flipDir;
    }
    float e = 1.0f;
    if (g_animOn) {
        float t = (float)(GetTickCount() - g_animStart) / (float)g_animMs;
        if (t >= 1.0f) g_animOn = false;
        else e = 1.0f - (1.0f - t) * (1.0f - t) * (1.0f - t);
    }
    if (canAnim) {
        if (g_animOn) dev->StretchRect(bb, &rc, g_new.surf, 0, D3DTEXF_NONE);
        else {
            dev->StretchRect(bb, &rc, g_last.surf, 0, D3DTEXF_NONE);
            g_haveLast = true;
        }
    }

    bool label = g_showPage && !g_nativeLabel && pages >= 2 && rectOk;   // fallback when the game's text controls are missing
    if (label && (page != g_labelPage || pages != g_labelPages || g_labelPx != h / 22)) {
        if (g_label) g_label->Release();
        wchar_t s[64];
        swprintf(s, 64, L"Page %d / %d", page + 1, pages);
        g_labelPx = h / 22;
        int px = g_labelPx < 14 ? 14 : g_labelPx;
        g_label = MakeLabel(dev, s, px, &g_labelW, &g_labelH);
        g_labelPage = page;
        g_labelPages = pages;
    }
    int pad = (*(int*)G_PADUI1 && *(int*)G_PADUI2) ? 1 : 0;
    if (label && (pad != g_hintPad || g_hintPx != h / 34)) {
        if (g_hint) g_hint->Release();
        g_hintPx = h / 34;
        int px = g_hintPx < 12 ? 12 : g_hintPx;
        g_hint = MakeLabel(dev, pad ? L"D-pad \x25C4 \x25BA  turn page" : L"\x2190 / \x2192  turn page", px,
                           &g_hintW, &g_hintH, L"Segoe UI", FW_SEMIBOLD);
        g_hintPad = pad;
    }
    if (!g_animOn && !(label && g_label)) {
        bb->Release();
        return;
    }
    if (g_sb) g_sb->Capture();
    IDirect3DSurface9* oldRT = 0;
    dev->GetRenderTarget(0, &oldRT);
    dev->SetRenderTarget(0, bb);
    if (SUCCEEDED(dev->BeginScene())) {
        if (g_animOn) {
            SetupStates(dev, bd, rc);
            dev->SetRenderState(D3DRS_ALPHABLENDENABLE, FALSE);
            dev->SetSamplerState(0, D3DSAMP_MINFILTER, D3DTEXF_POINT);
            dev->SetSamplerState(0, D3DSAMP_MAGFILTER, D3DTEXF_POINT);
            float off = (float)(int)(w * e);
            float dx = (float)g_animDir;
            Quad(dev, g_old.tex, rc.left - dx * off, (float)rc.top, (float)w, (float)h, 0xFFFFFFFF);
            Quad(dev, g_new.tex, rc.left + dx * (w - off), (float)rc.top, (float)w, (float)h, 0xFFFFFFFF);
        }
        if (label && g_label) {
            RECT all = {0, 0, (LONG)bd.Width, (LONG)bd.Height};
            SetupStates(dev, bd, all);
            dev->SetRenderState(D3DRS_ALPHABLENDENABLE, TRUE);
            // on the brown background under the centre spell, above the scroll row
            // (LabelX/LabelY: centre of the two lines, percent of the spell area)
            float cx = rc.left + w * g_labelX / 100.0f;
            float x = cx - g_labelW / 2.0f;
            if (x < rc.left) x = (float)rc.left;
            float y = rc.top + h * g_labelY / 100.0f - (g_labelH + (g_hint ? g_hintH : 0)) / 2.0f;
            Quad(dev, g_label, x + 2, y + 2, (float)g_labelW, (float)g_labelH, 0xC0000000);
            Quad(dev, g_label, x, y, (float)g_labelW, (float)g_labelH, 0xFFF1E6C8);
            if (g_hint) {
                float hx = cx - g_hintW / 2.0f, hy = y + g_labelH;
                if (hx < rc.left) hx = (float)rc.left;
                Quad(dev, g_hint, hx + 2, hy + 2, (float)g_hintW, (float)g_hintH, 0xC0000000);
                Quad(dev, g_hint, hx, hy, (float)g_hintW, (float)g_hintH, 0xFFB8C4CC);
            }
        }
        dev->EndScene();
    }
    if (oldRT) {
        dev->SetRenderTarget(0, oldRT);
        oldRT->Release();
    }
    if (g_sb) g_sb->Apply();
    dev->SetTexture(0, 0);
    bb->Release();
}

static void SafeFrame(IDirect3DDevice9* dev)
{
    __try {
        Frame(dev);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        g_broken = true;
        Log("overlay drawing stopped after an exception (code %08lx)", GetExceptionCode());
    }
}

static HRESULT STDMETHODCALLTYPE HkPresent(IDirect3DDevice9* dev, const RECT* a, const RECT* b, HWND w, const RGNDATA* r)
{
    static bool seen;
    if (!seen) {
        seen = true;
        Log("present: overlay drawing active");
    }
    if (!g_broken) SafeFrame(dev);
    return g_present(dev, a, b, w, r);
}

static HRESULT STDMETHODCALLTYPE HkReset(IDirect3DDevice9* dev, D3DPRESENT_PARAMETERS* pp)
{
    FreeDefaultPool();
    return g_reset(dev, pp);
}

static void HookSlot(void* obj, int slot, void* fn, void** orig)
{
    void** vt = *(void***)obj;
    if (vt[slot] == fn) return;
    DWORD old;
    VirtualProtect(&vt[slot], 4, PAGE_EXECUTE_READWRITE, &old);
    *orig = vt[slot];
    vt[slot] = fn;
    VirtualProtect(&vt[slot], 4, old, &old);
}

static void RehookPresent(void* dev)
{
    HookSlot(dev, 17, (void*)HkPresent, (void**)&g_present);
}

static HRESULT STDMETHODCALLTYPE HkCreateDevice(IDirect3D9* d3d, UINT ad, D3DDEVTYPE t, HWND w, DWORD f,
                                                D3DPRESENT_PARAMETERS* pp, IDirect3DDevice9** out)
{
    HRESULT hr = g_createDevice(d3d, ad, t, w, f, pp, out);
    if (SUCCEEDED(hr) && out && *out) {
        HookSlot(*out, 16, (void*)HkReset, (void**)&g_reset);
        HookSlot(*out, 17, (void*)HkPresent, (void**)&g_present);
        g_dev = *out;
        g_hkPresent = (void*)HkPresent;
        Log("device created %ux%u, overlay attached", pp ? pp->BackBufferWidth : 0, pp ? pp->BackBufferHeight : 0);
    }
    return hr;
}

extern "C" IDirect3D9* WINAPI MyDirect3DCreate9(UINT v)
{
    typedef IDirect3D9*(WINAPI * Fn)(UINT);
    IDirect3D9* d = g_fn[10] ? ((Fn)g_fn[10])(v) : 0;
    if (d) HookSlot(d, 16, (void*)HkCreateDevice, (void**)&g_createDevice);
    return d;
}

BOOL WINAPI DllMain(HINSTANCE inst, DWORD why, LPVOID)
{
    if (why == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(inst);
        char path[MAX_PATH];
        GetSystemDirectoryA(path, MAX_PATH);
        strcat(path, "\\d3d9.dll");
        g_real = LoadLibraryA(path);
        if (!g_real) return FALSE;
        for (int i = 0; i < 17; i++) g_fn[i] = GetProcAddress(g_real, g_names[i]);
        LoadSettings();
        Log("TWR overlay loaded");
        InstallGameHooks();
    }
    return TRUE;
}
