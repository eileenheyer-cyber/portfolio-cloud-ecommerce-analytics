#!/bin/zsh
# Builds "LUANDLA Operations.app" on the desktop: starts the dashboard, opens the browser, stops it on Quit.
# Run again if the project folder moves.
set -e
APP_DIR="${0:A:h}"
TARGET="$HOME/Desktop/LUANDLA Operations.app"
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

# Icon: three bars on white in the dashboard colours (light blue, blue, orange as in ui.py)
mkdir "$WORK/icon.iconset"
"$APP_DIR/.venv/bin/python" - "$WORK/icon.iconset" <<'PY'
import sys

from PIL import Image, ImageDraw, ImageFilter

S = 2048  # drawn at double size, so the edges stay smooth
TILE = (200, 200, 1848, 1848)
image = Image.new("RGBA", (S, S))
ImageDraw.Draw(image).rounded_rectangle((200, 224, 1848, 1872), 370, fill=(30, 40, 90, 70))
image = image.filter(ImageFilter.GaussianBlur(28))
mask = Image.new("L", (S, S))
ImageDraw.Draw(mask).rounded_rectangle(TILE, 370, fill=255)
shade = Image.linear_gradient("L").resize((S, S))
image.paste(Image.composite(Image.new("RGB", (S, S), "#E6E9F5"), Image.new("RGB", (S, S), "#FFFFFF"), shade), (0, 0), mask)
draw = ImageDraw.Draw(image)
for x, top, color in ((524, 1140, "#A9B8F5"), (884, 900, "#3D5BE0"), (1244, 620, "#EE8A45")):
    draw.rounded_rectangle((x, top, x + 280, 1500), 68, fill=color)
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
plutil -replace CFBundleName -string "LUANDLA Operations" "$PLIST"
codesign --force --sign - "$WORK/app.app" 2>/dev/null
[[ -e "$TARGET" ]] && rm -r "$TARGET"
mv "$WORK/app.app" "$TARGET"
rm -r "$WORK"
echo "Created: $TARGET"
