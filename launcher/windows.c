#include <windows.h>
#include <strsafe.h>
#include <wchar.h>

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR arguments, int show)
{
    (void)instance;
    (void)previous;
    (void)show;
    wchar_t directory[32768];
    wchar_t python[32768];
    wchar_t command[32768];
    DWORD length = GetModuleFileNameW(NULL, directory, ARRAYSIZE(directory));
    if (!length || length >= ARRAYSIZE(directory)) {
        goto failure;
    }
    wchar_t *separator = wcsrchr(directory, L'\\');
    if (!separator) {
        goto failure;
    }
    *separator = L'\0';
    if (FAILED(StringCchPrintfW(python, ARRAYSIZE(python), L"%ls\\resources\\python\\pythonw.exe", directory))
        || FAILED(StringCchPrintfW(command, ARRAYSIZE(command),
            L"\"%ls\" -B \"%ls\\resources\\launch.py\" %ls", python, directory, arguments))) {
        goto failure;
    }
    STARTUPINFOW startup = { .cb = sizeof(startup) };
    PROCESS_INFORMATION process = {0};
    if (!CreateProcessW(python, command, NULL, NULL, FALSE, 0, NULL, directory, &startup, &process)) {
        goto failure;
    }
    CloseHandle(process.hThread);
    CloseHandle(process.hProcess);
    return 0;

failure:
    MessageBoxW(NULL, L"Extract the complete translator ZIP before opening the launcher.",
                L"Love and Corruption Translator", MB_OK | MB_ICONERROR);
    return 1;
}
