# World Navigator SVE Patcher

为 [World Navigator](https://www.nexusmods.com/stardewvalley/mods/23805) 提供 Stardew Valley Expanded（SVE）地点名称兼容数据的工具仓库。

仓库包含两种可选的兼容方式：

- `install_sve_worldnav_i18n_bridge.py`：从本地 SVE 文件生成已注入 SVE 地点名称的 World Navigator `i18n` 文件。
- `install_sve_location_displayname_cp_bridge.py`：生成独立的 Content Patcher 内容包，将 SVE 的 `DisplayName` 写入 `Data/Locations`。这是推荐方式，因为不直接改动 World Navigator 的原始翻译文件。

## 前置条件

- Python 3.9 或更高版本（不需要第三方依赖）。
- 已安装 Stardew Valley、SMAPI、World Navigator、Content Patcher 和 Stardew Valley Expanded。

脚本的默认路径面向 macOS Steam 安装。其他平台或安装目录请通过命令行参数覆盖路径；先运行 `--help` 查看所有参数。

## 推荐：生成 Content Patcher 兼容包

先预览将生成的映射（不写文件）：

```sh
python3 install_sve_location_displayname_cp_bridge.py report
```

生成仓库内的可分发内容包：

```sh
python3 install_sve_location_displayname_cp_bridge.py install --target staging
```

输出位于 `locationDisplayNameCpBridge/[CP] World Navigator SVE DisplayName Bridge/`。将该目录复制到 Stardew Valley 的 `Mods` 目录，然后重启游戏或重载 Content Patcher 资源。

如需直接安装到 Mods 目录：

```sh
python3 install_sve_location_displayname_cp_bridge.py install --target installed
```

## 备用：生成 World Navigator 翻译文件

```sh
python3 install_sve_worldnav_i18n_bridge.py report
python3 install_sve_worldnav_i18n_bridge.py install
```

生成文件写入 `i18nSveAdapted/`；请在替换任何游戏文件前自行备份。

## 手动补充名称

`i18nPatchSource/default.json` 和 `i18nPatchSource/zh.json` 保存 SVE 不能自动解析或需要人工校正的 `Custom_*` 地点名称。修改两种语言后，重新运行相应的 `install` 命令即可。

## 开发与校验

所有检查都只依赖 Python 标准库：

```sh
make check
# 或
python3 -m unittest discover -s tests -v
```

检查会验证所有仓库内 JSON/JSONC 文件可由桥接器解析，并确保分发内容包引用的 i18n 键都存在。JSONC 文件允许注释和尾随逗号，请勿用普通 JSON 格式化工具直接覆盖它们。
