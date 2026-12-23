# OpenFEA Studio - Çevrimdışı (Offline) Sonlu Elemanlar Mukavemet Analiz Programı

**OpenFEA Studio**, Windows ortamında tamamen **çevrimdışı (offline)** çalışan, STEP (.step / .stp) CAD modellerini içe aktaran, Gmsh motoru ile B-Rep yüzey kimliklerini koruyarak yüksek kaliteli 3B katı ve kabuk mesh üreten, kendi geliştirdiğimiz yüksek başarımlı lineer elastik FEM çözücüsü ile statik mukavemet analizlerini çözen, çok katmanlı yakınsama ve gerilme tekilliği tespiti yapabilen profesyonel bir masaüstü mühendislik yazılımıdır.

Nihai ürün PyInstaller ile derlenmiş, çift tıklamayla çalışan bağımsız bir Windows dağıtımıdır (`OpenFEA.exe`).

---

## 1. Temel Yetenekler ve Mühendislik Özellikleri

### 1.1. CAD Geometri İçe Aktarma ve 3B Yüzey Seçimi
- **B-Rep Kimlik Koruması**: OpenCASCADE kernel tabanlı STEP okuyucu, modeldeki tüm B-Rep yüzeylerini (faces) kalıcı tamsayı etiketleriyle haritalar.
- **3B İnteraktif Seçim (Picking)**: Kullanıcı 3B ekranda yüzeylere tıklayarak doğrudan mesnet (sabitleme) ve yük yüzeylerini seçebilir. Seçili yüzeyler sarı/turuncu renkle dinamik olarak vurgulanır.
- **Geometri Bilgileri**: Modelin X, Y, Z boyutları, yüzey alanları, ağırlık merkezleri ve yüzey normal vektörleri otomatik listelenir.

### 1.2. Sonlu Elemanlar Ağı (Mesh) ve Kalite Raporlama
- **Eleman Tipleri**:
  - **Tetra10 (10 Düğümlü Kuadratik Tetrahedron)**: 4 noktalı tam Gauss integrasyonu, kesme kilitlenmesi yaşamaz, yüksek eğilme hassasiyeti.
  - **Tetra4 (4 Düğümlü Lineer Tetrahedron)**: 1 Gauss noktası, hızlı ön analiz.
  - **Hex8 (8 Düğümlü Hekzahedron)**: $2 \times 2 \times 2 = 8$ Gauss noktası ile izoparametrik katı eleman.
  - **Kabuk (Shell Tri3 / Quad4)**: Yüzey gövdeleri veya kalınlık girdisiyle plaka/kabuk analizi.
- **Detay Seviyeleri**: Kaba, Orta, İnce, Çok İnce hazır şablonları ve Özel (min/max boyut, eğrilik inceltmesi) parametreleri.
- **Mesh Kalite Metrikleri**:
  - Düğüm ve eleman sayıları
  - **SICN (Signed Inverted Condition Number)**: [-1, 1] aralığında eleman bozulma metriği
  - **En-Boy Oranı (Aspect Ratio)**
  - Kalite durumu rozeti ("Mükemmel", "İyi", "Kabul Edilebilir", "Kötü") ve bozuk eleman uyarısı.
- **Dondurmayan Arayüz**: Mesh üretimi arka plan iş parçacığında (`QThread`) ilerleme çubuğu ve iptal desteğiyle çalışır.

### 1.3. Sınır Koşulları ve Tutarlı Yük Dağıtımı
- **Mesnetler**:
  - **Tam Ankastre (Fixed)**: 3 serbestlik kilitli ($u_x = 0, u_y = 0, u_z = 0$).
  - **Seçmeli Serbestlik**: $u_x, u_y, u_z$ bileşenleri bağımsız kilitlenebilir.
  - **Kayıcı Mesnet** ve **Simetri Mesnedi**.
  - **Serbestlik Eliminasyonu (DOF Partitioning)**: Ceza yöntemi yerine serbestlik derecesi eliminasyonu uygulanır. Matris simetrisi ve pozitif tanımlılığı (SPD) korunur.
- **Yükler**:
  - **Yüzeye Toplam Kuvvet Vektörü (N)**: $F_x, F_y, F_z$ vektör yükü yüzey alanına göre tutarlı düğüm yüklerine dönüştürülür.
  - **Yüzeye Basınç (MPa)**: Yüzey normali doğrultusunda içe doğru etkiyen basınç integrali.
  - **Yerçekimi**: Standart $g = -9810\text{ mm/s}^2$ kütlesel yükleme.

### 1.4. Yüksek Başarımlı Çözücü ve Çok Katmanlı Yakınsama
- **Vektörel Montaj**: NumPy tensör işlemleriyle tüm eleman rijitlik matrisleri hesaplanır ve SciPy `coo_matrix` -> `csr_matrix` ile saniyeler içinde monte edilir.
- **Doğrudan Çözücü**: SciPy Sparse Direct Solver (`spsolve` / Cholesky).
- **Önkoşullandırılmış Eşlenik Gradyan (PCG)**: Jacobi ve ILU önkoşullayıcı, her adımda log-ölçek rezidü takibi.
- **h-Uyarlamalı (Adaptive) Mesh Döngüsü**:
  - Zienkiewicz-Zhu (ZZ) süperyakınsak gerilme düzeltme hata tahmini ($\|e\|_e$).
  - Hedef hata toleransı (varsayılan $\%2.0$) sağlanana kadar yüksek hatalı bölgeleri incelterek yeniden çözme.
- **Gerilme Tekilliği (Singularity) Mühendislik Tespiti**:
  - Keskin iç köşelerde veya noktasal mesnet kenarlarında maksimum gerilmenin sınırsız artışını algılar.
  - Deplasman ve enerji yakınsadığında kullanıcıya uyarı penceresi sunar; değerlendirme için tekillikten bağımsız $\%95$ persentil gerilmeyi gösterir.

### 1.5. Sonuç Görselleştirme ve Raporlama
- **Sonuç Alanları**: von Mises gerilmesi, asal gerilmeler ($S_1, S_3$), deplasman ($U_{\text{mag}}, U_x, U_y, U_z$), emniyet katsayısı ($S_y / \sigma_{vM}$).
- **Deformasyon Ölçekleyici**: $0\times$ (orijinal) ile $100\times$ büyütme slider'ı.
- **Kesit Düzlemi (Clipping)**: X, Y, Z eksenleri boyunca modeli keserek iç gerilmeleri görme.
- **Prob (Sorgu)**: 3B model üzerinde tıklanan düğümün tam koordinat, gerilme ve deplasman değerini sorgulama.
- **Statik Denge Kontrolü**: Uygulanan yükler ile toplam reaksiyon kuvvetleri otomatik karşılaştırılır ($\text{Hata} < \%0.1$).
- **Dışa Aktarma**:
  - Kendine yeten, gömülü CSS içeren modern **HTML / PDF Raporu**.
  - Tüm düğüm sonuçlarını içeren **CSV Dökümü**.
  - ParaView için tam 3B **VTU (.vtu)** görselleştirme dosyası.

---

## 2. Doğrulama ve Analitik Test Sonuçları (Doğrulama Özeti)

Yazılımın doğruluğu analitik mekanik çözümleriyle otomatik test edilmiş ve tüm kabul kriterleri sağlanmıştır:

| Test Senaryosu | Analitik Teori | FEM Çözümü | Hata Yüzdesi | Kabul Eşiği | Durum |
|---|---|---|---|---|---|
| **Irons Patch Testi** | Lineer deplasman / Sabit gerilme | $u_{\text{FEM}} = u_{\text{analitik}}$ | **$0.00\%$** ($10^{-17}$ mm) | $< 10^{-6}$ | **GEÇTİ (Mükemmel)** |
| **Düzgün Çekme Çubuğu** | $\delta = \frac{FL}{AE} = 0.047619$ mm | $\delta_{\text{FEM}} = 0.047642$ mm | **$0.05\%$** | $< 1.5\%$ | **GEÇTİ** |
| | $\sigma = \frac{F}{A} = 100.00$ MPa | $\sigma_{\text{FEM}} = 100.00$ MPa | **$0.00\%$** | $< 1.0\%$ | **GEÇTİ** |
| **Ankastre Konsol Kiriş** | $\delta_{\text{Timoshenko}} = 3.8392$ mm | $\delta_{\text{Kaba}} = 3.7960$ mm | $1.13\%$ | - | **Yakınsıyor** |
| | $\delta_{\text{Timoshenko}} = 3.8392$ mm | $\delta_{\text{Orta}} = 3.8130$ mm | $0.68\%$ | - | **Yakınsıyor** |
| | $\delta_{\text{Timoshenko}} = 3.8392$ mm | $\delta_{\text{İnce}} = 3.8193$ mm | **$0.52\%$** | $< 2.0\%$ | **GEÇTİ** |
| **Statik Denge Kontrolü** | $\sum \mathbf{R} + \sum \mathbf{F} = 0$ | $R_{\text{rezidü}} \approx 10^{-8}$ N | **$0.000000\%$** | $< 0.1\%$ | **GEÇTİ** |

---

## 3. Çalıştırma Talimatları

### 3.1. Bağımsız Çalıştırılabilir .exe Dağıtımı (Önerilen)
Yazılım tek bir klasör altında paketlenmiştir. Herhangi bir Python kurulumuna veya internet bağlantısına gerek yoktur:
1. `dist/OpenFEA/` klasörüne gidin.
2. `OpenFEA.exe` dosyasına çift tıklayarak çalıştırın.
3. Sol panelden `📁 STEP Dosyası Aç` butonuna basarak örnek modellerden birini (örneğin `dist/OpenFEA/sample_models/cantilever_beam.step`) seçip analize başlayın.

### 3.2. Kaynak Koddan Çalıştırma
```powershell
# Sanal ortamı aktive edin
..\venv\Scripts\Activate.ps1

# Test paketini çalıştırın
python tests/run_all_tests.py

# Arayüzü başlatın
python app/main.py
```

---

## 4. Birim Sistemi
Program boyunca tutarlı SI-mühendislik birim seti kullanılmaktadır:
- **Uzunluk**: milimetre ($mm$)
- **Kuvvet**: Newton ($N$)
- **Gerilme / Elastisite**: Megapaskal ($MPa = N/mm^2$)
- **Kütle / Özkütle**: ton ($ton$) / ton/mm³ ($1\text{ ton/mm}^3 = 10^9\text{ kg/m}^3$)
- **Yerçekimi İvmesi**: $9810\text{ mm/s}^2$ ($9.81\text{ m/s}^2$)
