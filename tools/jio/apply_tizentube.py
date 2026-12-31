#!/usr/bin/env python3
"""Apply TizenTubeCobalt customizations cleanly onto upstream youtube/cobalt 27.lts.

Configured for Jio Fiber STB (com.jio.yt package name for Jio voice/remote routing).
Every patch asserts its exact anchor exists and fails loudly on upstream drift.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path


ADDED_FILES = [
    "cobalt/android/apk/app/src/main/java/dev/cobalt/dial/DIALServer.java",
    "cobalt/android/apk/app/src/main/java/dev/cobalt/dial/DiscoveryServer.java",
    "cobalt/browser/h5vcc_tizentube/BUILD.gn",
    "cobalt/browser/h5vcc_tizentube/h5vcc_tizentube_impl.cc",
    "cobalt/browser/h5vcc_tizentube/h5vcc_tizentube_impl.h",
    "cobalt/browser/h5vcc_tizentube/public/mojom/BUILD.gn",
    "cobalt/browser/h5vcc_tizentube/public/mojom/h5vcc_tizentube.mojom",
    "cobalt/shell/android/java/res/drawable-hdpi/app_banner.png",
    "cobalt/shell/android/java/res/drawable-mdpi/app_banner.png",
    "cobalt/shell/android/java/res/drawable-xhdpi/app_banner.png",
    "cobalt/shell/android/java/res/drawable-xxhdpi/app_banner.png",
    "cobalt/shell/android/java/res/drawable-xxxhdpi/app_banner.png",
    "cobalt/shell/android/java/res/mipmap-hdpi/ic_app.png",
    "cobalt/shell/android/java/res/mipmap-mdpi/ic_app.png",
    "cobalt/shell/android/java/res/mipmap-xhdpi/ic_app.png",
    "cobalt/shell/android/java/res/mipmap-xxhdpi/ic_app.png",
    "cobalt/shell/android/java/res/mipmap-xxxhdpi/ic_app.png",
    "cobalt/shell/android/java/res/values/colors.xml",
    "cobalt/shell/android/java/res/values-de/strings.xml",
    "cobalt/shell/android/java/res/values-es/strings.xml",
    "cobalt/shell/android/java/res/values-fr/strings.xml",
    "cobalt/shell/android/java/res/values-it/strings.xml",
    "cobalt/shell/android/java/res/values-pl/strings.xml",
    "cobalt/shell/android/java/res/values-pl-rSP/strings.xml",
    "cobalt/shell/android/java/res/values-szl/strings.xml",
    "cobalt/shell/android/java/res/xml/file_paths.xml",
    "third_party/blink/renderer/modules/cobalt/h5vcc_tizen_tube/BUILD.gn",
    "third_party/blink/renderer/modules/cobalt/h5vcc_tizen_tube/h_5_vcc_tizen_tube.cc",
    "third_party/blink/renderer/modules/cobalt/h5vcc_tizen_tube/h_5_vcc_tizen_tube.h",
    "third_party/blink/renderer/modules/cobalt/h5vcc_tizen_tube/h_5_vcc_tizen_tube.idl",
]


def replace_once(text: str, old: str, new: str, label: str, start_after: str | None = None) -> str:
    offset = 0
    if start_after is not None:
        anchor_idx = text.find(start_after)
        if anchor_idx == -1:
            raise RuntimeError(f"[{label}] start anchor not found:\n{start_after}")
        offset = anchor_idx + len(start_after)

    idx = text.find(old, offset)
    if idx == -1:
        raise RuntimeError(f"[{label}] target snippet not found:\n{old}")
    # Ensure uniqueness within the scoped search region only when no start_after was given
    if start_after is None and text.find(old, idx + len(old)) != -1:
        raise RuntimeError(f"[{label}] target snippet matched multiple times:\n{old}")
    return text[:idx] + new + text[idx + len(old):]


def patch_file(src_root: Path, rel_path: str, transform) -> None:
    path = src_root / rel_path
    if not path.is_file():
        raise RuntimeError(f"Missing upstream file: {rel_path}")
    original = path.read_text(encoding="utf-8")
    updated = transform(original)
    if updated == original:
        raise RuntimeError(f"Patch made no changes to {rel_path}")
    path.write_text(updated, encoding="utf-8")
    print(f"  patched: {rel_path}")


def copy_added_files(src_root: Path, tt_root: Path) -> None:
    for rel_path in ADDED_FILES:
        src = tt_root / rel_path
        dst = src_root / rel_path
        if not src.is_file():
            raise RuntimeError(f"Missing TizenTubeCobalt source file: {rel_path}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        print(f"  copied:  {rel_path}")


def apply_all(
    src_root: Path,
    tt_root: Path,
    manifest_package: str,
    version_code: str,
    version_name: str,
    copy_files: bool,
) -> None:
    if copy_files:
        print("=== Copying TizenTubeCobalt added files & assets ===")
        copy_added_files(src_root, tt_root)

    print("=== Patching upstream youtube/cobalt files ===")

    # 1. cobalt/android/BUILD.gn
    def patch_android_build_gn(s: str) -> str:
        s = replace_once(
            s,
            '    "manifest_package=dev.cobalt.coat",',
            f'    "manifest_package={manifest_package}",',
            "cobalt/android/BUILD.gn:manifest_package",
        )
        s = replace_once(
            s,
            '    "apk/app/src/main/java/dev/cobalt/media/VideoSurfaceView.java",',
            '    "apk/app/src/main/java/dev/cobalt/media/VideoSurfaceView.java",\n'
            '    "apk/app/src/main/java/dev/cobalt/dial/DIALServer.java",\n'
            '    "apk/app/src/main/java/dev/cobalt/dial/DiscoveryServer.java",',
            "cobalt/android/BUILD.gn:dial_sources",
            start_after='android_library("cobalt_main_java") {',
        )
        s = replace_once(
            s,
            "  include_size_info = is_official_build\n}",
            "  include_size_info = is_official_build\n"
            f'  version_code = "{version_code}"\n'
            f'  version_name = "{version_name}"\n'
            "}",
            "cobalt/android/BUILD.gn:version",
            start_after='android_apk("cobalt_apk") {',
        )
        return s

    patch_file(src_root, "cobalt/android/BUILD.gn", patch_android_build_gn)

    # 2. BaseStarboardBridge.java
    BASE_BRIDGE_IMPORTS_OLD = (
        "import android.app.ActivityManager;\n"
        "import android.app.Service;"
    )
    BASE_BRIDGE_IMPORTS_NEW = (
        "import android.app.ActivityManager;\n"
        "import android.app.AlertDialog;\n"
        "import android.app.PictureInPictureParams;\n"
        "import android.app.Service;"
    )
    BASE_BRIDGE_IMPORTS2_OLD = "import android.hardware.input.InputManager;"
    BASE_BRIDGE_IMPORTS2_NEW = (
        "import android.hardware.display.DisplayManager;\n"
        "import android.hardware.input.InputManager;"
    )
    BASE_BRIDGE_IMPORTS3_OLD = "import android.view.InputDevice;"
    BASE_BRIDGE_IMPORTS3_NEW = (
        "import android.provider.Settings;\n"
        "import android.util.Rational;\n"
        "import android.view.Display;\n"
        "import android.view.InputDevice;"
    )

    TIZENTUBE_BRIDGE_METHODS = """  @CalledByNative
  protected boolean installAppFromURL(String url) {
    java.util.concurrent.ExecutorService executor =
        java.util.concurrent.Executors.newSingleThreadExecutor();
    android.os.Handler mainHandler = new android.os.Handler(android.os.Looper.getMainLooper());
    executor.execute(() -> {
      java.io.File apkFile = new java.io.File(mAppContext.getFilesDir(), "downloaded_app.apk");
      boolean success = false;
      try (java.io.InputStream in = new java.net.URL(url).openStream();
           java.io.OutputStream out = new java.io.FileOutputStream(apkFile)) {
        byte[] buffer = new byte[8192];
        int len;
        while ((len = in.read(buffer)) != -1) {
          out.write(buffer, 0, len);
        }
        out.flush();
        success = true;
      } catch (Exception e) {
        Log.e(TAG, "Failed to download APK", e);
      }
      if (success) {
        mainHandler.post(() -> {
          try {
            android.net.Uri contentUri = androidx.core.content.FileProvider.getUriForFile(
                mAppContext,
                mAppContext.getPackageName() + ".fileprovider",
                apkFile);
            android.content.Intent installIntent =
                new android.content.Intent(android.content.Intent.ACTION_VIEW);
            installIntent.setDataAndType(contentUri, "application/vnd.android.package-archive");
            installIntent.setFlags(
                android.content.Intent.FLAG_GRANT_READ_URI_PERMISSION
                    | android.content.Intent.FLAG_ACTIVITY_NEW_TASK);
            Activity activity = mActivityHolder.get();
            if (activity != null) {
              activity.startActivity(installIntent);
            } else {
              mAppContext.startActivity(installIntent);
            }
          } catch (Exception e) {
            Log.e(TAG, "Failed to launch APK installer", e);
          }
        });
      }
      executor.shutdown();
    });
    return true;
  }

  @CalledByNative
  protected String getVersion() {
    try {
      android.content.pm.PackageInfo packageInfo =
          mAppContext.getPackageManager().getPackageInfo(mAppContext.getPackageName(), 0);
      return packageInfo.versionName;
    } catch (android.content.pm.PackageManager.NameNotFoundException e) {
      Log.e(TAG, "Failed to get package info", e);
      return "unknown";
    }
  }

  @CalledByNative
  protected String getBrandAndModel() {
    return Settings.Global.getString(mAppContext.getContentResolver(), "device_name");
  }

  @CalledByNative
  protected String getArchitecture() {
    return Build.SUPPORTED_ABIS[0];
  }

  @CalledByNative
  protected void setFrameRate(float frameRate) {
    if (Build.VERSION.SDK_INT < 30) {
      return;
    }
    Activity activity = mActivityHolder.get();
    if (activity == null) {
      return;
    }
    Display defaultDisplay = activity.getWindowManager().getDefaultDisplay();
    DisplayManager displayManager =
        (DisplayManager) mAppContext.getSystemService(Context.DISPLAY_SERVICE);

    boolean canBeSeamless = false;
    int strategy = 1;
    if (Build.VERSION.SDK_INT >= 31) {
      float[] supportedRefreshRates = defaultDisplay.getMode().getAlternativeRefreshRates();
      for (float rate : supportedRefreshRates) {
        if (Math.abs(rate - frameRate) < 0.1f || isMultiple(rate, frameRate, 0.1f)) {
          canBeSeamless = true;
          break;
        }
      }

      int contentPreference = displayManager.getMatchContentFrameRateUserPreference();
      if (contentPreference == DisplayManager.MATCH_CONTENT_FRAMERATE_NEVER) {
        return;
      } else if (contentPreference == DisplayManager.MATCH_CONTENT_FRAMERATE_SEAMLESSS_ONLY) {
        if (canBeSeamless) {
          strategy = Surface.CHANGE_FRAME_RATE_ONLY_IF_SEAMLESS;
        }
      } else {
        strategy = Surface.CHANGE_FRAME_RATE_ALWAYS;
      }
    }

    if (activity instanceof CobaltActivity) {
      if (Build.VERSION.SDK_INT == 30) {
        ((CobaltActivity) activity).setFrameRate(frameRate, 0);
      } else if (Build.VERSION.SDK_INT >= 31) {
        ((CobaltActivity) activity).setFrameRate(frameRate, strategy);
      }
    }
  }

  @CalledByNative
  protected void enterPIP() {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
      Activity activity = mActivityHolder.get();
      if (activity != null
          && activity.getPackageManager().hasSystemFeature(PackageManager.FEATURE_PICTURE_IN_PICTURE)) {
        Rational aspectRatio = new Rational(1920, 1080);
        PictureInPictureParams params =
            new PictureInPictureParams.Builder().setAspectRatio(aspectRatio).build();
        activity.enterPictureInPictureMode(params);
      }
    }
  }

  @CalledByNative
  protected boolean hasSystemFeature(String featureName) {
    return mAppContext.getPackageManager().hasSystemFeature(featureName);
  }

  @CalledByNative
  protected void showAlertDialog(String title, String message) {
    Activity activity = mActivityHolder.get();
    if (activity == null) {
      return;
    }
    activity.runOnUiThread(() -> {
      new AlertDialog.Builder(activity)
          .setTitle(title)
          .setMessage(message)
          .setPositiveButton(android.R.string.ok, null)
          .show();
    });
  }

  private static boolean isMultiple(float refreshRate, float fps, float tolerance) {
    float ratio = refreshRate / fps;
    float nearestInt = Math.round(ratio);
    return Math.abs(ratio - nearestInt) < (tolerance / fps);
  }

  /** A wrapper of the android.util.Size class to be used by JNI. */"""

    def patch_base_bridge(s: str) -> str:
        s = replace_once(s, BASE_BRIDGE_IMPORTS_OLD, BASE_BRIDGE_IMPORTS_NEW, "BaseStarboardBridge:imports1")
        s = replace_once(s, BASE_BRIDGE_IMPORTS2_OLD, BASE_BRIDGE_IMPORTS2_NEW, "BaseStarboardBridge:imports2")
        s = replace_once(s, BASE_BRIDGE_IMPORTS3_OLD, BASE_BRIDGE_IMPORTS3_NEW, "BaseStarboardBridge:imports3")
        s = replace_once(
            s,
            "  /** A wrapper of the android.util.Size class to be used by JNI. */",
            TIZENTUBE_BRIDGE_METHODS,
            "BaseStarboardBridge:methods",
        )
        return s

    patch_file(
        src_root,
        "cobalt/android/apk/app/src/main/java/dev/cobalt/coat/BaseStarboardBridge.java",
        patch_base_bridge,
    )

    # 3. CobaltActivity.java
    def patch_cobalt_activity(s: str) -> str:
        if "import android.view.Surface;" not in s:
            s = replace_once(
                s,
                "import android.view.KeyEvent;",
                "import android.view.KeyEvent;\nimport android.view.Surface;",
                "CobaltActivity:SurfaceImport",
            )
        s = replace_once(
            s,
            "import dev.cobalt.coat.javabridge.HTMLMediaElementExtension;",
            "import dev.cobalt.coat.javabridge.HTMLMediaElementExtension;\n"
            "import dev.cobalt.dial.DIALServer;\n"
            "import dev.cobalt.dial.DiscoveryServer;",
            "CobaltActivity:DialImports",
        )
        s = replace_once(
            s,
            "    if (KeyEvent.isGamepadButton(keyCode) || KeyboardUtils.isPartnerFallbackKey(keyCode)) {\n"
            "      return super.onKeyDown(keyCode, event);",
            "    if (KeyEvent.isGamepadButton(keyCode)\n"
            "        || keyCode == KeyEvent.KEYCODE_VOLUME_UP\n"
            "        || keyCode == KeyEvent.KEYCODE_VOLUME_DOWN\n"
            "        || keyCode == KeyEvent.KEYCODE_VOLUME_MUTE\n"
            "        || KeyboardUtils.isPartnerFallbackKey(keyCode)) {\n"
            "      return super.onKeyDown(keyCode, event);",
            "CobaltActivity:onKeyDown",
        )
        s = replace_once(
            s,
            "    if (KeyEvent.isGamepadButton(keyCode) || KeyboardUtils.isPartnerFallbackKey(keyCode)) {\n"
            "      return super.onKeyUp(keyCode, event);",
            "    if (KeyEvent.isGamepadButton(keyCode)\n"
            "        || keyCode == KeyEvent.KEYCODE_VOLUME_UP\n"
            "        || keyCode == KeyEvent.KEYCODE_VOLUME_DOWN\n"
            "        || keyCode == KeyEvent.KEYCODE_VOLUME_MUTE\n"
            "        || KeyboardUtils.isPartnerFallbackKey(keyCode)) {\n"
            "      return super.onKeyUp(keyCode, event);",
            "CobaltActivity:onKeyUp",
        )
        s = replace_once(
            s,
            "  protected void onCreate(Bundle savedInstanceState) {\n"
            "    super.onCreate(savedInstanceState);\n",
            "  protected void onCreate(Bundle savedInstanceState) {\n"
            "    super.onCreate(savedInstanceState);\n\n"
            "    startDIALServers();\n",
            "CobaltActivity:onCreate",
        )
        s = replace_once(
            s,
            "  protected void onStart() {\n"
            "    StartupGuard.getInstance().setStartupMilestone(StartupGuard.ACTIVITY_ON_RESUME);",
            "  private void startDIALServers() {\n"
            "    try {\n"
            "      DIALServer.getInstance().start(this);\n"
            "      DiscoveryServer.getInstance().start(this);\n"
            '      Log.i(TAG, "DIAL servers started");\n'
            "    } catch (Exception e) {\n"
            '      Log.e(TAG, "Failed to start DIAL servers: " + e.getMessage());\n'
            "    }\n"
            "  }\n\n"
            "  @Override\n"
            "  protected void onStart() {\n"
            "    StartupGuard.getInstance().setStartupMilestone(StartupGuard.ACTIVITY_ON_RESUME);\n"
            "    startDIALServers();",
            "CobaltActivity:onStart",
        )
        s = replace_once(
            s,
            "\n}\n",
            "\n  public void setFrameRate(float frameRate, int strategy) {\n"
            "    if (Build.VERSION.SDK_INT < 30) {\n"
            "      return;\n"
            "    }\n"
            "    runOnUiThread(() -> {\n"
            "      Surface videoSurface = VideoSurfaceView.getCurrentSurface();\n"
            "      if (videoSurface == null) {\n"
            "        return;\n"
            "      }\n"
            "      if (Build.VERSION.SDK_INT == 30) {\n"
            "        videoSurface.setFrameRate(frameRate, Surface.FRAME_RATE_COMPATIBILITY_FIXED_SOURCE);\n"
            "      } else if (Build.VERSION.SDK_INT >= 31) {\n"
            "        videoSurface.setFrameRate(\n"
            "            frameRate, Surface.FRAME_RATE_COMPATIBILITY_FIXED_SOURCE, strategy);\n"
            "      }\n"
            "    });\n"
            "  }\n"
            "}\n",
            "CobaltActivity:setFrameRate",
            start_after="static void unregister(CobaltActivity activity, Object callback)",
        )
        # Remove the duplicated @Override right above startDIALServers if present
        s = s.replace("@Override\n  private void startDIALServers()", "private void startDIALServers()", 1)
        return s

    patch_file(
        src_root,
        "cobalt/android/apk/app/src/main/java/dev/cobalt/coat/CobaltActivity.java",
        patch_cobalt_activity,
    )

    # 4. cobalt/browser/BUILD.gn
    patch_file(
        src_root,
        "cobalt/browser/BUILD.gn",
        lambda s: replace_once(
            s,
            '    "//cobalt/browser/h5vcc_system",\n'
            '    "//cobalt/browser/h5vcc_system/public/mojom",',
            '    "//cobalt/browser/h5vcc_system",\n'
            '    "//cobalt/browser/h5vcc_system/public/mojom",\n'
            '    "//cobalt/browser/h5vcc_tizentube",\n'
            '    "//cobalt/browser/h5vcc_tizentube/public/mojom",',
            "cobalt/browser/BUILD.gn",
        ),
    )

    # 5. cobalt/browser/cobalt_browser_interface_binders.cc
    def patch_binders(s: str) -> str:
        s = replace_once(
            s,
            '#include "cobalt/browser/h5vcc_native_stability/public/mojom/h5vcc_native_stability.mojom.h"',
            '#include "cobalt/browser/h5vcc_native_stability/public/mojom/h5vcc_native_stability.mojom.h"\n'
            '#include "cobalt/browser/h5vcc_tizentube/h5vcc_tizentube_impl.h"\n'
            '#include "cobalt/browser/h5vcc_tizentube/public/mojom/h5vcc_tizentube.mojom.h"',
            "binders:include",
        )
        s = replace_once(
            s,
            "  binder_map->Add<h5vcc_platform_service::mojom::H5vccPlatformServiceManager>(\n"
            "      base::BindRepeating(&h5vcc_platform_service::\n"
            "                              H5vccPlatformServiceManagerImpl::GetOrCreate));",
            "  binder_map->Add<h5vcc_platform_service::mojom::H5vccPlatformServiceManager>(\n"
            "      base::BindRepeating(&h5vcc_platform_service::\n"
            "                              H5vccPlatformServiceManagerImpl::GetOrCreate));\n"
            "  binder_map->Add<h5vcc_tizentube::mojom::H5vccTizentube>(\n"
            "      base::BindRepeating(&h5vcc_tizentube::H5vccTizentubeImpl::Create));",
            "binders:register",
        )
        return s

    patch_file(src_root, "cobalt/browser/cobalt_browser_interface_binders.cc", patch_binders)

    # 6. cobalt/browser/cobalt_content_browser_client.cc
    def patch_cbc_cc(s: str) -> str:
        if "#include <variant>" not in s:
            s = replace_once(
                s,
                "#include <string>",
                "#include <string>\n#include <variant>",
                "cbc.cc:variant",
            )
        s = replace_once(
            s,
            "std::string GetCobaltUserAgent() {\n",
            "std::string GetCobaltUserAgent() {\n"
            "  if (!CobaltContentBrowserClient::GetUserAgentOverride().empty()) {\n"
            "    return CobaltContentBrowserClient::GetUserAgentOverride();\n"
            "  }\n",
            "cbc.cc:GetCobaltUserAgent",
        )
        s = replace_once(
            s,
            "}  // namespace cobalt\n",
            "std::string CobaltContentBrowserClient::GetUserAgentOverride() {\n"
            "  const auto& settings = GlobalFeatures::GetInstance()->GetSettings();\n"
            '  const auto it = settings.find("user_agent_override");\n'
            "  if (it != settings.end()) {\n"
            "    if (const auto* ua_override = std::get_if<std::string>(&it->second);\n"
            "        ua_override != nullptr && !ua_override->empty()) {\n"
            "      return *ua_override;\n"
            "    }\n"
            "  }\n"
            "  return std::string();\n"
            "}\n\n"
            "}  // namespace cobalt\n",
            "cbc.cc:GetUserAgentOverride",
            start_after="CobaltContentBrowserClient::SetUserAgentCrashAnnotation",
        )
        return s

    patch_file(src_root, "cobalt/browser/cobalt_content_browser_client.cc", patch_cbc_cc)

    # 7. cobalt/browser/cobalt_content_browser_client.h
    patch_file(
        src_root,
        "cobalt/browser/cobalt_content_browser_client.h",
        lambda s: replace_once(
            s,
            "  void DispatchFocus();\n",
            "  void DispatchFocus();\n\n"
            "  // User agent override support\n"
            "  static std::string GetUserAgentOverride();\n",
            "cbc.h:GetUserAgentOverride",
        ),
    )

    # 8. cobalt/shell/android/BUILD.gn
    def patch_shell_build_gn(s: str) -> str:
        s = replace_once(
            s,
            '    "java/res/drawable-xhdpi/app_banner.png",',
            '    "java/res/drawable-hdpi/app_banner.png",\n'
            '    "java/res/drawable-mdpi/app_banner.png",\n'
            '    "java/res/drawable-xhdpi/app_banner.png",\n'
            '    "java/res/drawable-xxhdpi/app_banner.png",\n'
            '    "java/res/drawable-xxxhdpi/app_banner.png",',
            "shell/BUILD.gn:banners",
        )
        s = replace_once(
            s,
            '    "java/res/mipmap-xxhdpi/ic_app.png",',
            '    "java/res/mipmap-xxhdpi/ic_app.png",\n'
            '    "java/res/mipmap-xxxhdpi/ic_app.png",',
            "shell/BUILD.gn:icons",
        )
        s = replace_once(
            s,
            '    "java/res/values/strings.xml",',
            '    "java/res/values/strings.xml",\n'
            '    "java/res/values-de/strings.xml",\n'
            '    "java/res/values-es/strings.xml",\n'
            '    "java/res/values-fr/strings.xml",\n'
            '    "java/res/values-it/strings.xml",\n'
            '    "java/res/values-pl/strings.xml",\n'
            '    "java/res/values-pl-rSP/strings.xml",\n'
            '    "java/res/values-szl/strings.xml",',
            "shell/BUILD.gn:localized_strings",
        )
        s = replace_once(
            s,
            '    "java/res/values/styles.xml",',
            '    "java/res/values/styles.xml",\n'
            '    "java/res/xml/file_paths.xml",',
            "shell/BUILD.gn:file_paths",
        )
        return s

    patch_file(src_root, "cobalt/shell/android/BUILD.gn", patch_shell_build_gn)

    # 9. cobalt/shell/android/shell_apk/AndroidManifest.xml.jinja2
    def patch_manifest(s: str) -> str:
        s = replace_once(
            s,
            '    <uses-permission android:name="android.permission.GET_ACCOUNTS"/>',
            '    <uses-permission android:name="android.permission.GET_ACCOUNTS"/>\n'
            '    <uses-permission android:name="android.permission.REQUEST_INSTALL_PACKAGES"/>',
            "manifest:install_perm",
        )
        s = replace_once(
            s,
            '    <uses-permission android:name="android.permission.FOREGROUND_SERVICE_MEDIA_PLAYBACK" />',
            '    <uses-permission android:name="android.permission.FOREGROUND_SERVICE_MEDIA_PLAYBACK"/>\n'
            "    <!-- DIAL server requires permission to query running apps and tasks -->\n"
            '    <uses-permission android:name="android.permission.QUERY_ALL_PACKAGES" />\n'
            '    <uses-permission android:name="android.permission.GET_TASKS" />',
            "manifest:dial_perms",
        )
        s = replace_once(
            s,
            'android:label="{% block application_label %}Cobalt Shell{% endblock %}">',
            'android:label="{% block application_label %}TizenTube{% endblock %}">',
            "manifest:label",
        )
        s = replace_once(
            s,
            'android:configChanges="keyboard|keyboardHidden|navigation|orientation|screenSize|uiMode"\n'
            '                  android:windowSoftInputMode="adjustResize"\n'
            '                  android:exported="true">',
            'android:configChanges="keyboard|keyboardHidden|navigation|orientation|screenSize|smallestScreenSize|screenLayout|uiMode"\n'
            '                  android:windowSoftInputMode="adjustResize"\n'
            '                  android:supportsPictureInPicture="true"\n'
            '                  android:exported="true">',
            "manifest:activity_attrs",
        )
        s = replace_once(
            s,
            '<meta-data android:name="cobalt.APP_URL" android:value="https://www.youtube.com/tv"/>',
            '<meta-data android:name="cobalt.APP_URL" android:value="https://www.youtube.com/tv?additionalDataUrl=http://localhost:8012/apps/YouTube"/>',
            "manifest:app_url",
        )
        s = replace_once(
            s,
            '<meta-data android:name="cobalt.ENABLE_SPLASH_SCREEN" android:value="true"/>',
            '<meta-data android:name="cobalt.ENABLE_SPLASH_SCREEN" android:value="true"/>\n'
            '            <meta-data android:name="com.google.android.tv.pip.category" android:value="communication" />',
            "manifest:pip_category",
        )
        s = replace_once(
            s,
            "        <!-- Disables at startup init of Emoji2. See http://crbug.com/1205141 -->",
            "        <provider\n"
            '          android:name="androidx.core.content.FileProvider"\n'
            '          android:authorities="{{ manifest_package }}.fileprovider"\n'
            '          android:exported="false"\n'
            '          android:grantUriPermissions="true">\n'
            "          <meta-data\n"
            '            android:name="android.support.FILE_PROVIDER_PATHS"\n'
            '            android:resource="@xml/file_paths" />\n'
            "        </provider>\n\n"
            "        <!-- Disables at startup init of Emoji2. See http://crbug.com/1205141 -->",
            "manifest:fileprovider",
        )
        return s

    patch_file(src_root, "cobalt/shell/android/shell_apk/AndroidManifest.xml.jinja2", patch_manifest)

    # 10. starboard/android/shared/base_starboard_bridge.cc
    TT_STARBOARD_CC = """
// TizenTube Cobalt APIs
bool StarboardBridge::InstallAppFromURL(JNIEnv* env, const char* url) const {
  SB_CHECK(env);
  return Java_BaseStarboardBridge_installAppFromURL(
      env, j_starboard_bridge_, ConvertUTF8ToJavaString(env, url));
}

std::string StarboardBridge::GetVersion(JNIEnv* env) const {
  SB_CHECK(env);
  return ConvertJavaStringToUTF8(
      env, Java_BaseStarboardBridge_getVersion(env, j_starboard_bridge_));
}

std::string StarboardBridge::GetArchitecture(JNIEnv* env) const {
  SB_CHECK(env);
  return ConvertJavaStringToUTF8(
      env, Java_BaseStarboardBridge_getArchitecture(env, j_starboard_bridge_));
}

std::string StarboardBridge::GetBrandAndModel(JNIEnv* env) const {
  SB_CHECK(env);
  return ConvertJavaStringToUTF8(
      env, Java_BaseStarboardBridge_getBrandAndModel(env, j_starboard_bridge_));
}

void StarboardBridge::SetFrameRate(JNIEnv* env, float frame_rate) const {
  SB_CHECK(env);
  Java_BaseStarboardBridge_setFrameRate(env, j_starboard_bridge_, frame_rate);
}

void StarboardBridge::EnterPIP(JNIEnv* env) const {
  SB_CHECK(env);
  Java_BaseStarboardBridge_enterPIP(env, j_starboard_bridge_);
}

bool StarboardBridge::HasSystemFeature(JNIEnv* env, const char* feature_name) const {
  SB_CHECK(env);
  return Java_BaseStarboardBridge_hasSystemFeature(
      env, j_starboard_bridge_, ConvertUTF8ToJavaString(env, feature_name));
}

void StarboardBridge::ShowAlertDialog(JNIEnv* env,
                                      const char* title,
                                      const char* message) const {
  SB_CHECK(env);
  Java_BaseStarboardBridge_showAlertDialog(
      env, j_starboard_bridge_, ConvertUTF8ToJavaString(env, title),
      ConvertUTF8ToJavaString(env, message));
}
"""
    patch_file(
        src_root,
        "starboard/android/shared/base_starboard_bridge.cc",
        lambda s: replace_once(
            s,
            "void StarboardBridge::SetStartupMilestone(jint milestone) const {",
            TT_STARBOARD_CC + "\nvoid StarboardBridge::SetStartupMilestone(jint milestone) const {",
            "base_starboard_bridge.cc:apis",
        ),
    )

    # 11. starboard/android/shared/starboard_bridge.h
    def patch_sb_h(s: str) -> str:
        if '#include "base/android/jni_android.h"' not in s:
            s = replace_once(
                s,
                '#include "base/memory/singleton.h"',
                '#include "base/android/jni_android.h"\n'
                '#include "base/android/scoped_java_ref.h"\n'
                '#include "base/memory/singleton.h"',
                "starboard_bridge.h:includes",
            )
        s = replace_once(
            s,
            "  void HideSplashScreen(JNIEnv* env) const;",
            "  void HideSplashScreen(JNIEnv* env) const;\n\n"
            "  // TizenTube Cobalt APIs\n"
            "  bool InstallAppFromURL(JNIEnv* env, const char* url) const;\n"
            "  std::string GetVersion(JNIEnv* env) const;\n"
            "  std::string GetArchitecture(JNIEnv* env) const;\n"
            "  std::string GetBrandAndModel(JNIEnv* env) const;\n"
            "  void SetFrameRate(JNIEnv* env, float frame_rate) const;\n"
            "  void EnterPIP(JNIEnv* env) const;\n"
            "  bool HasSystemFeature(JNIEnv* env, const char* feature_name) const;\n"
            "  void ShowAlertDialog(JNIEnv* env, const char* title, const char* message) const;",
            "starboard_bridge.h:apis",
        )
        return s

    patch_file(src_root, "starboard/android/shared/starboard_bridge.h", patch_sb_h)

    # 12. third_party/blink/renderer/bindings/generated_in_modules.gni
    patch_file(
        src_root,
        "third_party/blink/renderer/bindings/generated_in_modules.gni",
        lambda s: replace_once(
            s,
            '    "$root_gen_dir/third_party/blink/renderer/bindings/modules/v8/v8_h_5_vcc_system.h",',
            '    "$root_gen_dir/third_party/blink/renderer/bindings/modules/v8/v8_h_5_vcc_system.h",\n'
            '    "$root_gen_dir/third_party/blink/renderer/bindings/modules/v8/v8_h_5_vcc_tizen_tube.cc",\n'
            '    "$root_gen_dir/third_party/blink/renderer/bindings/modules/v8/v8_h_5_vcc_tizen_tube.h",',
            "generated_in_modules.gni",
        ),
    )

    # 13. third_party/blink/renderer/bindings/idl_in_modules.gni
    patch_file(
        src_root,
        "third_party/blink/renderer/bindings/idl_in_modules.gni",
        lambda s: replace_once(
            s,
            '            "//third_party/blink/renderer/modules/cobalt/h5vcc_system/h_5_vcc_system.idl",',
            '            "//third_party/blink/renderer/modules/cobalt/h5vcc_system/h_5_vcc_system.idl",\n'
            '            "//third_party/blink/renderer/modules/cobalt/h5vcc_tizen_tube/h_5_vcc_tizen_tube.idl",',
            "idl_in_modules.gni",
        ),
    )

    # 14. third_party/blink/renderer/core/dom/document.cc
    INJECT_SNIPPET = """  load_event_progress_ = kLoadEventInProgress;

  // TizenTube userscript injection.
  if (IsA<HTMLDocument>(this)) {
    Element* script_container = head();
    if (!script_container) {
      script_container = documentElement();
    }
    if (script_container) {
      auto* script = CreateRawElement(html_names::kScriptTag);
      double epoch_time =
          base::Time::Now().InMillisecondsFSinceUnixEpochIgnoringNull();
      std::string url =
          std::string("https://cdn.jsdelivr.net/npm/@foxreis/tizentube/dist/userScript.js?v=") +
          std::to_string(epoch_time);
      script->setAttribute(html_names::kSrcAttr, AtomicString(url.c_str()));
      script_container->appendChild(script);

      // Check JSDelivr reachability on startup and show alert dialog if blocked.
      auto* request_script = CreateRawElement(html_names::kScriptTag);
      std::string check_script = R"(
        const errMsg = 'JSDelivr is not reachable, TizenTube userscript will not be loaded. This can happen due to network issues (such as your DNS server not resolving cdn.jsdelivr.net) or if your ISP is blocking access to JSDelivr.';
        fetch('https://cdn.jsdelivr.net/npm/@foxreis/tizentube/dist/userScript.js', { method: 'HEAD' })
          .then(response => {
            if (!response.ok) {
              console.error('JSDelivr is not reachable. Status:', response.status);
              h5vcc.tizentube.ShowAlertDialog('Error', errMsg);
            }
          })
          .catch(() => {
            h5vcc.tizentube.ShowAlertDialog('Error', errMsg);
          });
      )";
      request_script->setTextContent(AtomicString(check_script.c_str()));
      script_container->appendChild(request_script);
    }
  }"""
    patch_file(
        src_root,
        "third_party/blink/renderer/core/dom/document.cc",
        lambda s: replace_once(
            s,
            "  load_event_progress_ = kLoadEventInProgress;",
            INJECT_SNIPPET,
            "document.cc:inject",
            start_after="void Document::ImplicitClose() {",
        ),
    )

    # 15. third_party/blink/renderer/core/frame/csp/content_security_policy.cc
    patch_file(
        src_root,
        "third_party/blink/renderer/core/frame/csp/content_security_policy.cc",
        lambda s: replace_once(
            s,
            "  CSPCheckResult result = CSPCheckResult::Allowed();",
            "  CSPCheckResult result = CSPCheckResult::Allowed();\n\n"
            "  // TizenTube CSP allowlist\n"
            "  const Vector<std::string> kAllowList = {\n"
            '      "cdn.jsdelivr.net",\n'
            '      "api.github.com",\n'
            '      "sponsor.ajay.app",\n'
            '      "dearrow-thumb.ajay.app",\n'
            '      "tizentube.app",\n'
            "  };\n"
            "  if (kAllowList.Contains(url.Host().Utf8())) {\n"
            "    return true;\n"
            "  }",
            "content_security_policy.cc:allowlist",
        ),
    )

    # 16. third_party/blink/renderer/modules/BUILD.gn
    patch_file(
        src_root,
        "third_party/blink/renderer/modules/BUILD.gn",
        lambda s: replace_once(
            s,
            '      "//third_party/blink/renderer/modules/cobalt/h5vcc_system",',
            '      "//third_party/blink/renderer/modules/cobalt/h5vcc_system",\n'
            '      "//third_party/blink/renderer/modules/cobalt/h5vcc_tizen_tube",',
            "modules/BUILD.gn",
        ),
    )

    # 17. third_party/blink/renderer/modules/cobalt/BUILD.gn
    patch_file(
        src_root,
        "third_party/blink/renderer/modules/cobalt/BUILD.gn",
        lambda s: replace_once(
            s,
            '    "//third_party/blink/renderer/modules/cobalt/h5vcc_system",',
            '    "//third_party/blink/renderer/modules/cobalt/h5vcc_system",\n'
            '    "//third_party/blink/renderer/modules/cobalt/h5vcc_tizen_tube",',
            "modules/cobalt/BUILD.gn",
        ),
    )

    # 18. third_party/blink/renderer/modules/cobalt/h_5_vcc.{cc,h,idl}
    def patch_h5vcc_cc(s: str) -> str:
        s = replace_once(
            s,
            '#include "third_party/blink/renderer/modules/cobalt/h5vcc_system/h_5_vcc_system.h"',
            '#include "third_party/blink/renderer/modules/cobalt/h5vcc_system/h_5_vcc_system.h"\n'
            '#include "third_party/blink/renderer/modules/cobalt/h5vcc_tizen_tube/h_5_vcc_tizen_tube.h"',
            "h_5_vcc.cc:include",
        )
        s = replace_once(
            s,
            "      updater_(MakeGarbageCollected<H5vccUpdater>(window)),",
            "      tizentube_(MakeGarbageCollected<H5vccTizenTube>(window)),\n"
            "      updater_(MakeGarbageCollected<H5vccUpdater>(window)),",
            "h_5_vcc.cc:ctor",
        )
        s = replace_once(
            s,
            "  visitor->Trace(updater_);",
            "  visitor->Trace(tizentube_);\n"
            "  visitor->Trace(updater_);",
            "h_5_vcc.cc:trace",
        )
        return s

    patch_file(src_root, "third_party/blink/renderer/modules/cobalt/h_5_vcc.cc", patch_h5vcc_cc)

    def patch_h5vcc_h(s: str) -> str:
        s = replace_once(
            s,
            "class H5vccSystem;",
            "class H5vccSystem;\nclass H5vccTizenTube;",
            "h_5_vcc.h:fwd",
        )
        s = replace_once(
            s,
            "  H5vccUpdater* updater() { return updater_; }",
            "  H5vccTizenTube* tizentube() { return tizentube_; }\n"
            "  H5vccUpdater* updater() { return updater_; }",
            "h_5_vcc.h:getter",
        )
        s = replace_once(
            s,
            "  Member<H5vccUpdater> updater_;",
            "  Member<H5vccTizenTube> tizentube_;\n"
            "  Member<H5vccUpdater> updater_;",
            "h_5_vcc.h:member",
        )
        return s

    patch_file(src_root, "third_party/blink/renderer/modules/cobalt/h_5_vcc.h", patch_h5vcc_h)

    patch_file(
        src_root,
        "third_party/blink/renderer/modules/cobalt/h_5_vcc.idl",
        lambda s: replace_once(
            s,
            "    readonly attribute H5vccUpdater updater;",
            "    readonly attribute H5vccTizenTube tizentube;\n"
            "    readonly attribute H5vccUpdater updater;",
            "h_5_vcc.idl",
        ),
    )

    print("=== All TizenTubeCobalt patches applied cleanly ===")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", required=True, type=Path)
    parser.add_argument("--tizentube", required=True, type=Path)
    parser.add_argument("--package", default="com.jio.yt")
    parser.add_argument("--version-code", default="204")
    parser.add_argument("--version-name", default="2.0.4")
    parser.add_argument("--skip-copy", action="store_true")
    args = parser.parse_args()

    apply_all(
        src_root=args.upstream,
        tt_root=args.tizentube,
        manifest_package=args.package,
        version_code=args.version_code,
        version_name=args.version_name,
        copy_files=not args.skip_copy,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
