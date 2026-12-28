using System.Linq;using UnityEditor;using UnityEditor.Build.Reporting;using UnityEditor.SceneManagement;using UnityEngine;using UnityEngine.Rendering;
public static class Derle{
 public static void Yap(){
  PlayerSettings.SetUseDefaultGraphicsAPIs(BuildTarget.StandaloneWindows64,false);PlayerSettings.SetGraphicsAPIs(BuildTarget.StandaloneWindows64,new[]{GraphicsDeviceType.Direct3D12,GraphicsDeviceType.Vulkan});
  PlayerSettings.enableFrameTimingStats=true;PlayerSettings.runInBackground=true;PlayerSettings.fullScreenMode=FullScreenMode.Windowed;PlayerSettings.defaultScreenWidth=1600;PlayerSettings.defaultScreenHeight=830;PlayerSettings.resizableWindow=true;PlayerSettings.productName="VrOlcum";
  var s=EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);new GameObject("olc").AddComponent<FpsOlc>();EditorSceneManager.SaveScene(s,"Assets/Olcum/Olcum.unity");
  var r=BuildPipeline.BuildPlayer(new BuildPlayerOptions{scenes=new[]{"Assets/Olcum/Olcum.unity"},locationPathName="C:/spirula/unity_test/cikti/VrOlcum.exe",target=BuildTarget.StandaloneWindows64,options=BuildOptions.None});
  Debug.Log($"DERLEME {r.summary.result} hata {r.summary.totalErrors} sure {r.summary.totalTime}");EditorApplication.Exit(r.summary.result==BuildResult.Succeeded?0:3);}
}
