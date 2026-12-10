# Stores an Open Cloud key as a user environment variable (default name ROBLOX_GROUP_KEY, for a group-owned game).
# Run it yourself in a terminal: the key is typed into a masked prompt, never shown, and never goes through chat.
#   powershell -ExecutionPolicy Bypass -File "$env:USERPROFILE\.claude\skills\roblox-game-health\scripts\set_group_key.ps1"
#   powershell -ExecutionPolicy Bypass -File "...\set_group_key.ps1" -Name ROBLOX_ANALYTICS_KEY   # your personal key
# The group key sits beside ROBLOX_ANALYTICS_KEY (your personal key, with the analytics and ads scopes) and does not
# replace it. On macOS or Linux, export the variable in your shell profile instead.
param([string]$Name = "ROBLOX_GROUP_KEY")

$secure = Read-Host -Prompt "Paste the API key for $Name, then press Enter" -AsSecureString
$plain = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))
if ([string]::IsNullOrWhiteSpace($plain)) {
    Write-Host "Nothing was entered; nothing was stored."
    exit 1
}
[Environment]::SetEnvironmentVariable($Name, $plain.Trim(), "User")
$plain = $null
Write-Host "Stored as $Name ($([Environment]::GetEnvironmentVariable($Name,'User').Length) characters). Open a new terminal for it to show up."
