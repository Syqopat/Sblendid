# Sblendid — Final Plan (geri bildirim entegre)

## Mimari (3 katman, değişmedi)
1. **Transport**: Resmi Blender Lab MCP (addon → Blender 5.2, config → ZCode). Scriptler düz Python, boru-bağımsız. Yedek zinciri: topluluk blender-mcp → mini köprü → `blender -b`. **KURAL: Transport spike kanıtlanmadan bilgi tabanına tek satır yatırım yok.**
2. **Bilgi** (`references/`): alan klasörleri, her reçete gerçek Blender'da doğrulanır.
3. **Gözlem** (`scripts/` + `schemas/`): dump / screenshot / mp4 / checkpoint.

## Entegre edilen düzeltmeler

**Sürüm & doğrulama durumu**: Manifest tam sürüm bilgisi tutar (`bpy.app.version_string` + build hash), doğrulama anında otomatik yazılır. Durumlar: `verified` / `failed` / `untested` / `stale`. "5.2'de doğrulandı" artık ölçülebilir iddia.

**Modüler scene dump**: Schema bölümlü: `scene`, `objects`, `geometry`, `modifiers`, `rigging`, `animation`, `diagnostics` (eksik referans + yapısal uyarılar). Varsayılan çıktı özet; ayrıntılı bölümler isteğe bağlı. Kimlik: obje adına değil `session_uid` + nitelikli yola dayalı kararlı kimlik (isimler kayıt olarak durur, tek anahtar olmaz).

**Canlı/headless test ayrımı**: Transport+exec → canlı MCP (zorunlu ama paketin tamamı ona bağımlı değil). Scene dump+schema → headless veya canlı. Keyframe/F-curve → headless. MP4 üretim+dosya doğrulama → headless. Viewport screenshot → gerçek GUI. Uçtan uca görsel kabul → gerektiğinde canlı.

**Checkpoint güvenliği**: İsimlendirme `checkpoint_NNNN_<zaman>_<slug>.blend` (`.sblendid/checkpoints/`). Kayıt sonrası bütünlük kontrolü (dosya var + yeniden açılıp doğrulanır). Yükleme sonrası temel sahne doğrulaması. Başarısız işlemde önceki checkpoint'e dönüş (`restore-last`). Saklama politikası: son N (varsayılan 10), eskiler budanır. Kural: checkpoint doğrulanmadan yıkıcı işlem başlamaz. Güvenlik notu: checkpoint Python çalıştırma güvenliği sağlamaz — MCP yalnız localhost'a bağlanır, dış ağ kapalı (install.md'de belgelenir).

**Manifest = doğrulama kaydı**: Kayıt yapısı: `{id, domain, file, blender_version, status, verified_at, test, notes}`. Senkron testi beş şeyi denetler: dosyalar mevcut mu, ID'ler benzersiz mi, `verified` kayıtların doğrulama bilgisi eksiksiz mi, referans verilen testler gerçekten var mı, silinmiş/taşınmış dosyaya işaret eden kayıt var mı.

## Uygulama sırası (onaylanan 8 adım)
1. **Repo & kurulum**: dizinler, git init, SKILL.md iskeleti, README, symlink (`~/.zcode/skills/sblendid`).
2. **Transport spike**: 5.2'ye bağlan → küp yarat → sonucu oku → bağlantıyı kapat/yeniden aç. Başarısızsa yedek zinceri; boru çalışana kadar ilerleme yok.
3. **Schema & scene dump**: JSON sözleşmesi + modüler bölümler; küçük test sahnesiyle doğrula.
4. **Checkpoint & screenshot**: gözlem + kurtarma mekanizmaları çalışır.
5. **Headless altyapı & testler**: batch, F-curve kontrolü, render + MP4 doğrulaması; canlı/headless işaretli test paketi.
6. **İlk uçtan uca prototip**: basit karakter → IK → ağırlıklar → animasyon → görsel kontrol.
7. **Bilgi tabanı**: reçeteler alan alan, her biri manifest üzerinden izlenerek.
8. **SKILL.md finali**: workflow + karar ağacı yalnızca kanıtlanmış araçlara göre — varsayımsal yetenek yazılmaz.

## Kilometre taşı 1 (dikey dilim)
> ZCode Blender 5.2'ye bağlanır; sahne oluşturur; JSON ile okur; screenshot alır; animasyonu MP4 üretir; checkpoint kaydedip geri yükler. Hepsi testlerle doğrulanır.

Bu geçilmeden alan genişletme yok. examples/ kabul testi çıktılarıyla dolar.

## Dizin yapısı
```
Sblendid/
├── SKILL.md, README.md, install.md
├── references/{bpy-52-notes.md, modeling/, rigging/, animation/,
│               materials-lighting/, geometry-nodes/, rendering/}
├── scripts/{scene_dump.py, screenshot.py, anim_preview.py, checkpoint.py, bg_run.py}
├── tests/{test_transport.py, test_scene_dump.py, test_animation.py, fixtures/}
├── schemas/scene_dump.schema.json
├── examples/
└── manifests/recipe-manifest.json
```