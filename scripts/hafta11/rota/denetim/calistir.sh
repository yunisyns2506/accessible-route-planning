#!/bin/bash
# Rota denetimi: C# kodunu derler, 128 rotayı döker, SciPy ile karşılaştırır. Gereken: .NET SDK 8+, Python (numpy, scipy)
set -e
cd "$(dirname "$0")"
U=../../unity/Assets/KatRota
D=$(dirname "$(readlink -f "$(command -v dotnet)")")
R=$(ls -d "$D"/packs/Microsoft.NETCore.App.Ref/*/ref/net* | tail -1)
S=$(basename "$(ls -d "$D"/shared/Microsoft.NETCore.App/* | tail -1)")
mkdir -p cikti
dotnet "$(ls "$D"/sdk/*/Roslyn/bincore/csc.dll | tail -1)" -nologo -langversion:9 -optimize+ -nowarn:CS0649,CS1701 -out:cikti/rota_dokum.dll $(for f in "$R"/*.dll; do echo "-r:$f"; done) RotaDokum.cs $U/RotaCekirdek.cs
echo "{\"runtimeOptions\":{\"framework\":{\"name\":\"Microsoft.NETCore.App\",\"version\":\"$S\"},\"configProperties\":{\"System.Globalization.Invariant\":true,\"System.Globalization.PredefinedCulturesOnly\":false}}}" > cikti/rota_dokum.runtimeconfig.json
dotnet cikti/rota_dokum.dll $U/Resources cikti/rotalar.json
python3 dogrula.py $U/Resources cikti/rotalar.json
