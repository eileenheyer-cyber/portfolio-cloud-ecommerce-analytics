#!/bin/zsh
# Builds "LUANDLA Dashboard.app" on the desktop: starts the dashboard, opens the browser, stops it on Quit.
# Run again if the project folder moves.
set -e
APP_DIR="${0:A:h}"
TARGET="$HOME/Desktop/LUANDLA Dashboard.app"
WORK="$(mktemp -d)"

if [[ -e "$TARGET" ]]; then
    # Only ever replace our own app
    [[ "$(defaults read "$TARGET/Contents/Info" CFBundleIdentifier 2>/dev/null)" == "de.luandla.dashboard" ]] \
        || { echo "$TARGET exists and is not this dashboard. Nothing changed."; exit 1; }
fi

cat > "$WORK/launcher.applescript" <<SCRIPT
property appDir : "$APP_DIR"
property dashboardUrl : "http://localhost:8501"
property serverPid : ""

on isRunning()
    try
        do shell script "/usr/bin/curl -fs -m 2 " & dashboardUrl & "/_stcore/health"
        return true
    on error
        return false
    end try
end isRunning

on run
    if not isRunning() then
        try
            set serverPid to do shell script "cd " & quoted form of appDir & " && export PATH=/opt/homebrew/bin:\$PATH && { nohup .venv/bin/python -m streamlit run streamlit_app.py --server.port 8501 > \$HOME/Library/Logs/luandla-dashboard.log 2>&1 & echo \$!; }"
        on error errorText
            display alert "The dashboard could not start" message errorText
            quit
            return
        end try
        repeat 60 times
            if isRunning() then exit repeat
            delay 0.5
        end repeat
    end if
    if isRunning() then
        open location dashboardUrl
    else
        display alert "The dashboard did not start" message "Details: Library/Logs/luandla-dashboard.log in your home folder"
        quit
    end if
end run

on reopen
    open location dashboardUrl
end reopen

on quit
    if serverPid is not "" then
        try
            do shell script "/bin/ps -p " & serverPid & " -o command= | /usr/bin/grep -q streamlit && /bin/kill " & serverPid
        end try
        set serverPid to ""
    end if
    continue quit
end quit
SCRIPT
osacompile -s -o "$WORK/app.app" "$WORK/launcher.applescript"

# Icon: three bars in the dashboard colours
mkdir "$WORK/icon.iconset"
"$APP_DIR/.venv/bin/python" - "$WORK/icon.iconset" <<'PY'
import sys

from PIL import Image, ImageDraw

image = Image.new("RGBA", (1024, 1024))
draw = ImageDraw.Draw(image)
draw.rounded_rectangle((100, 100, 924, 924), 185, fill="#222A33")
for x, top, color in ((270, 560, "#B8C0CA"), (450, 440, "#BCD4C7"), (630, 290, "#73A48A")):
    draw.rounded_rectangle((x, top, x + 124, 740), 18, fill=color)
for size in (16, 32, 128, 256, 512):
    for scale in (1, 2):
        name = f"icon_{size}x{size}{'@2x' if scale == 2 else ''}.png"
        image.resize((size * scale,) * 2, Image.LANCZOS).save(f"{sys.argv[1]}/{name}")
PY
iconutil -c icns "$WORK/icon.iconset" -o "$WORK/app.app/Contents/Resources/applet.icns"
rm -f "$WORK/app.app/Contents/Resources/Assets.car"
PLIST="$WORK/app.app/Contents/Info.plist"
plutil -remove CFBundleIconName "$PLIST" 2>/dev/null || true
plutil -replace CFBundleIconFile -string applet "$PLIST"
plutil -replace CFBundleIdentifier -string de.luandla.dashboard "$PLIST"
codesign --force --sign - "$WORK/app.app" 2>/dev/null
[[ -e "$TARGET" ]] && rm -r "$TARGET"
mv "$WORK/app.app" "$TARGET"
rm -r "$WORK"
echo "Created: $TARGET"
