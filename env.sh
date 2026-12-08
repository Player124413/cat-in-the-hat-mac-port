# Source this before working on the port:  source env.sh
eval "$(/opt/homebrew/bin/brew shellenv)"
export VULKAN_SDK="$HOME/VulkanSDK/1.4.357.1/macOS"
export PATH="$VULKAN_SDK/bin:$PATH"
# The SDK is unpacked, not installed system-wide: point its loader at MoltenVK
# and let the runtime find libdxcompiler (what the SDK's setup-env.sh sets)
export VK_DRIVER_FILES="$VULKAN_SDK/share/vulkan/icd.d/MoltenVK_icd.json"
export DYLD_LIBRARY_PATH="$VULKAN_SDK/lib${DYLD_LIBRARY_PATH:+:$DYLD_LIBRARY_PATH}"
export JAVA_HOME="$(/opt/homebrew/bin/brew --prefix openjdk@25)/libexec/openjdk.jdk/Contents/Home"
export GHIDRA_HOME="$(/opt/homebrew/bin/brew --prefix ghidra)/libexec"
export CC=clang CXX=clang++
PORT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]:-${(%):-%x}}")" && pwd)"
if [ -f "$PORT_ROOT/.venv/bin/activate" ]; then source "$PORT_ROOT/.venv/bin/activate"; fi
