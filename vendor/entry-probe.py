#!/usr/bin/env python3
# UniXNUDxe 入口探针：入口第一行直写帧缓冲全屏红停 5 秒
import pathlib, sys
tree = pathlib.Path(sys.argv[1] if len(sys.argv)>1 else "tree")
p = tree/"package/UniXNUPkg/Driver/UniXNUDxe/UniXNUDxe.c"
if not p.exists(): sys.exit(f"missing {p}")
t = p.read_text()
if "EntryProbeRed" in t:
    print("already applied"); raise SystemExit(0)
inc = "#include <Protocol/LoadedImage.h>"
assert t.count(inc)==1, "include anchor"
t = t.replace(inc, inc+"\n#include <Protocol/GraphicsOutput.h>")
anchor = "  Path = FindApplication (ImageHandle);"
assert t.count(anchor)==1, "entry anchor"
helper = '''
STATIC VOID EntryProbeRed (VOID)
{
  EFI_GRAPHICS_OUTPUT_PROTOCOL *Gop;
  UINT32 *Fb; UINTN X, Y, W, H, Stride;
  if (EFI_ERROR (gBS->LocateProtocol (&gEfiGraphicsOutputProtocolGuid, NULL, (VOID **)&Gop))) return;
  W = Gop->Mode->Info->HorizontalResolution;
  H = Gop->Mode->Info->VerticalResolution;
  Stride = Gop->Mode->Info->PixelsPerScanLine;
  if (Gop->Mode->FrameBufferBase != 0) {
    Fb = (UINT32 *)(UINTN)Gop->Mode->FrameBufferBase;
    for (Y = 0; Y < H; Y++)
      for (X = 0; X < W; X++)
        Fb[Y * Stride + X] = 0x00FF0000;
  } else {
    EFI_GRAPHICS_OUTPUT_BLT_PIXEL Red = { 0, 0, 255, 0 };
    Gop->Blt (Gop, &Red, EfiBltVideoFill, 0, 0, 0, 0, W, H, 0);
  }
  gBS->Stall (5000000);
}

'''
entry = "EFI_STATUS\nEFIAPI\nUniXNUDxeEntry ("
assert t.count(entry)==1, "entry fn anchor"
t = t.replace(entry, helper+entry)
t = t.replace(anchor, "  EntryProbeRed ();\n"+anchor)
p.write_text(t)
print("entry probe applied")
