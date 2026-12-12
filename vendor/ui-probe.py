#!/usr/bin/env python3
# Pad 6 Pro 显示探针：给 UniXNULib/Ui.c 的 UniXNUUiInit 注入 GOP 模式枚举 +
# 强制 SetMode(1800x2880 优先) + 直写帧缓冲四色块测试图，停留 8 秒后继续原菜单。
# 用法：python3 ui-probe.py <tree根目录>。幂等；找不到锚点报错退出。
import os
import sys

MARKER = "UNIXNU_UI_PROBE"
ANCHOR = "      Ui->Mode   = UniXNUUiGraphics;\n"

PROBE = """      Ui->Mode   = UniXNUUiGraphics;
      //
      // UNIXNU_UI_PROBE (liuqin bring-up): enumerate GOP modes, force
      // 1800x2880 (fallback 2880x1800), then paint a four-quadrant test
      // pattern by writing the frame buffer directly, bypassing Blt.
      //
      {
        UINT32  ProbeMode;
        UINTN   ProbeInfoSize;
        EFI_GRAPHICS_OUTPUT_MODE_INFORMATION  *ProbeInfo;
        INT32   ProbePick;

        ProbePick = -1;
        for (ProbeMode = 0; ProbeMode < Ui->Gop->Mode->MaxMode; ProbeMode++) {
          ProbeInfo = NULL;
          if (!EFI_ERROR (Ui->Gop->QueryMode (Ui->Gop, ProbeMode, &ProbeInfoSize, &ProbeInfo)) && (ProbeInfo != NULL)) {
            UniXNULog (
              "probe: mode %u %ux%u fmt %u ppsl %u",
              ProbeMode,
              ProbeInfo->HorizontalResolution,
              ProbeInfo->VerticalResolution,
              (UINT32)ProbeInfo->PixelFormat,
              ProbeInfo->PixelsPerScanLine
              );
            if ((ProbeInfo->HorizontalResolution == 1800) && (ProbeInfo->VerticalResolution == 2880)) {
              ProbePick = (INT32)ProbeMode;
            } else if ((ProbePick < 0) && (ProbeInfo->HorizontalResolution == 2880) && (ProbeInfo->VerticalResolution == 1800)) {
              ProbePick = (INT32)ProbeMode;
            }

            FreePool (ProbeInfo);
          }
        }

        UniXNULog ("probe: current mode %u, pick %d", Ui->Gop->Mode->Mode, ProbePick);
        if ((ProbePick >= 0) && ((UINT32)ProbePick != Ui->Gop->Mode->Mode)) {
          UniXNULog ("probe: SetMode %d -> %r", ProbePick, Ui->Gop->SetMode (Ui->Gop, (UINT32)ProbePick));
        }

        if ((Ui->Gop->Mode->FrameBufferBase != 0) && (Ui->Gop->Mode->Info != NULL)) {
          UINT32  *Fb;
          UINT32  Pw;
          UINT32  Ph;
          UINT32  Ppsl;
          UINT32  Px;
          UINT32  Py;

          Fb   = (UINT32 *)(UINTN)Ui->Gop->Mode->FrameBufferBase;
          Pw   = Ui->Gop->Mode->Info->HorizontalResolution;
          Ph   = Ui->Gop->Mode->Info->VerticalResolution;
          Ppsl = Ui->Gop->Mode->Info->PixelsPerScanLine;
          if (Ppsl < Pw) {
            Ppsl = Pw;
          }

          for (Py = 0; Py < Ph; Py++) {
            for (Px = 0; Px < Pw; Px++) {
              UINT32  Color;

              if (Py < Ph / 2) {
                Color = (Px < Pw / 2) ? 0x00FF0000 : 0x0000FF00;
              } else {
                Color = (Px < Pw / 2) ? 0x000000FF : 0x00FFFFFF;
              }

              Fb[Py * Ppsl + Px] = Color;
            }
          }

          UniXNULog ("probe: painted %ux%u ppsl %u fb 0x%lx", Pw, Ph, Ppsl, (UINT64)Ui->Gop->Mode->FrameBufferBase);
          gBS->Stall (8000000);
        } else {
          UniXNULog ("probe: no frame buffer base, BltOnly");
          gBS->Stall (2000000);
        }
      }
"""


def main():
    if len(sys.argv) != 2:
        print("usage: ui-probe.py <tree-root>", file=sys.stderr)
        return 2
    path = os.path.join(
        sys.argv[1], "package/UniXNUPkg/Library/UniXNULib/Ui.c"
    )
    if not os.path.isfile(path):
        print(f"ui-probe: Ui.c not found at {path}", file=sys.stderr)
        return 1
    with open(path, encoding="utf-8") as f:
        text = f.read()
    if MARKER in text:
        print("ui-probe: already patched, skipping")
        return 0
    if text.count(ANCHOR) != 1:
        print(
            f"ui-probe: anchor count {text.count(ANCHOR)} != 1, aborting",
            file=sys.stderr,
        )
        return 1
    text = text.replace(ANCHOR, PROBE, 1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print("ui-probe: patched", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
