"use strict";
const D = window.STOK;
const $ = id => document.getElementById(id);
const NAMA = { utama: "Model utama", mentah: "Model mentah", acuan: "Aturan sederhana" };
const LAPIS = ["Sangat jarang laku", "Jarang laku", "Sedang", "Laku", "Sangat laku"];
const HARI = ["Min", "Sen", "Sel", "Rab", "Kam", "Jum", "Sab"];
const BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul"];
const angka = (x, d = 1) => x.toLocaleString("id-ID", { minimumFractionDigits: d, maximumFractionDigits: d });
const rupiah = x => "Rp" + Math.round(x).toLocaleString("id-ID");
const tanggal = (awal, i) => { const t = new Date(awal + "T00:00:00Z"); t.setUTCDate(t.getUTCDate() + i); return t; };
const tgl = t => `${t.getUTCDate()} ${BULAN[t.getUTCMonth()]}`;

// ---- perhitungan (sama dengan src/keputusan.py) ----
const tingkatAman = (cu, co) => cu + co === 0 ? 0.5 : cu / (cu + co);
const batasi = (q, k) => Math.min(Math.max(q, k[0]), k[k.length - 1]);
function interpolasi(nilai, kisi, q) {
  q = batasi(q, kisi);
  let i = 0;
  while (i < kisi.length - 2 && kisi[i + 1] <= q) i++;
  const w = (q - kisi[i]) / (kisi[i + 1] - kisi[i]);
  return (1 - w) * nilai[i] + w * nilai[i + 1];
}
const saranStok = (kuantil, q) => interpolasi(kuantil, D.kuantil, q);
const biaya = (stok, minta, cu, co) => cu * Math.max(minta - stok, 0) + co * Math.max(stok - minta, 0);
const biayaUji = (dunia, m, cu, co) => {
  const k = D.kurva[dunia][m], q = tingkatAman(cu, co);
  return cu * interpolasi(k.kurang, D.kisi, q) + co * interpolasi(k.lebih, D.kisi, q);
};

// ---- keadaan ----
const pilihan = () => ({
  s: D.deret[+$("deret").value], cu: +$("cu").value, co: +$("co").value,
  m: document.querySelector("[name=cara]:checked").value,
});

function gambarRak({ s, cu, co, m }) {
  const q = tingkatAman(cu, co);
  const puncak = Math.max(...s.uji, ...["utama", "mentah", "acuan"].flatMap(k => s[k].map(v => v[4])), 0.1) * 1.03;
  const persen = v => `${100 * v / puncak}%`;
  $("rak").innerHTML = s.uji.map((minta, i) => {
    const stok = saranStok(s[m][i], q), habis = s.habis[i] > 0, t = tanggal(D.awal_uji, i);
    const terjual = Math.min(stok, minta), kurang = minta - stok;
    const kotak = [`<div class="isi" style="height:${persen(terjual)}"></div>`];
    let ket;
    if (Math.abs(kurang) < 0.05) {
      ket = "pas";
    } else if (kurang > 0) {
      kotak.push(`<div class="kurang" style="bottom:${persen(stok)};height:${persen(kurang)}"></div>`);
      ket = `kurang ${angka(kurang)}`;
    } else {
      kotak.push(`<div class="${habis ? "tahu" : "sisa"}" style="bottom:${persen(minta)};height:${persen(-kurang)}"></div>`);
      ket = `sisa ${angka(-kurang)}`;
    }
    if (habis) ket = kurang >= 0.05 ? `kurang ${angka(kurang)} atau lebih` : `habis ${s.habis[i]} jam`;
    const baca = `${HARI[t.getUTCDay()]} ${tgl(t)}: saran stok ${angka(stok)}, penjualan tercatat ${angka(minta)}, ${ket}`;
    return `<div class="hari" role="img" aria-label="${baca}" title="${baca}"><div class="lubang">${kotak.join("")}</div>
      <div class="label">${angka(stok)}</div><div class="ket"><b><span>${HARI[t.getUTCDay()]}</span> <span>${tgl(t)}</span></b>${ket}</div></div>`;
  }).join("");
  $("judul-rak").textContent = `Toko ${s.toko}, produk ${s.produk}: saran ${NAMA[m].toLowerCase()}`;

  const nilai = s.uji.map((_, i) => i).filter(i => s.habis[i] === 0);
  const total = k => nilai.reduce((a, i) => a + biaya(saranStok(s[k][i], q), s.uji[i], cu, co), 0);
  $("mingguan").innerHTML = nilai.length
    ? `Biaya salah stok pada ${nilai.length} hari dengan stok lengkap: ` +
      Object.keys(NAMA).map(k => `${NAMA[k].toLowerCase()} <strong>${rupiah(total(k))}</strong>`).join(", ") +
      ". Ini satu contoh. Hasil semua toko ada di bawah."
    : "Stok produk ini habis setiap hari selama minggu uji, jadi biayanya tidak bisa dihitung.";
}

function gambarTingkat({ cu, co }) {
  $("cu-nilai").textContent = rupiah(cu);
  $("co-nilai").textContent = rupiah(co);
  const q = tingkatAman(cu, co), qb = batasi(q, D.kuantil);
  $("tingkat").innerHTML = `Stok ditujukan agar cukup pada <strong>${angka(100 * qb, 0)}%</strong> hari.` +
    (Math.abs(q - qb) > 1e-9 ? ` Hitungan biayanya ${angka(100 * q, 0)}%, tetapi model hanya mencakup 50-90%.` : "");
}

let letakTitik = null;
function gambarRiwayat({ s, m }) {
  const wadah = $("grafik"), L = Math.max(wadah.clientWidth - 20, 280), T = 300;
  const a = { l: 40, r: 12, t: 12, b: 30 }, n = s.catat.length, N = n + 7;
  const maks = Math.max(...s.catat, ...(m === "utama" ? s.pulih : []), ...s.uji, ...s[m].map(v => v[4]), 0.5) * 1.06;
  const x = i => a.l + (L - a.l - a.r) * i / (N - 1), y = v => T - a.b - (T - a.t - a.b) * v / maks;
  const jalur = (v, geser = 0) => v.map((p, i) => `${i ? "L" : "M"}${x(i + geser).toFixed(1)} ${y(p).toFixed(1)}`).join("");
  const pita = (atas, bawah, geser = 0) => jalur(atas, geser) +
    bawah.map((p, i) => [i, p]).reverse().map(([i, p]) => `L${x(i + geser).toFixed(1)} ${y(p).toFixed(1)}`).join("") + "Z";
  const kasar = maks / 4, pangkat = 10 ** Math.floor(Math.log10(kasar));
  const langkah = [1, 2, 5, 10].map(k => k * pangkat).find(k => k >= kasar), sumbu = [];
  for (let v = 0; v <= maks; v += langkah) sumbu.push(v);
  const jarak = L < 520 ? 14 : 7, warna = `var(--${m})`, batas = (x(n - 1) + x(n)) / 2;
  const tengah = s[m].map(v => v[0]), atas = s[m].map(v => v[4]);
  wadah.innerHTML = `<svg height="${T}" viewBox="0 0 ${L} ${T}" role="img" aria-label="Penjualan 28 hari terakhir dan prakiraan 7 hari">
    ${sumbu.map(v => `<line x1="${a.l}" x2="${L - a.r}" y1="${y(v)}" y2="${y(v)}" stroke="#d5dce7"/><text x="${a.l - 8}" y="${y(v) + 4}" text-anchor="end">${angka(v, langkah < 1 ? (langkah < 0.1 ? 2 : 1) : 0)}</text>`).join("")}
    ${Array.from({ length: N }, (_, i) => i).filter(i => i % jarak === 0).map(i => `<text x="${x(i)}" y="${T - 8}" text-anchor="${i ? "middle" : "start"}">${tgl(tanggal(D.mulai, i))}</text>`).join("")}
    ${m === "utama" ? `<path d="${pita(s.pulih, s.catat)}" fill="var(--utama)" opacity=".3"/>` : ""}
    <path d="${jalur(s.catat)}" fill="none" stroke="#51607a" stroke-width="2" stroke-linejoin="round"/>
    <line x1="${batas}" x2="${batas}" y1="${a.t}" y2="${T - a.b}" stroke="#51607a" stroke-dasharray="6 4"/>
    <path d="${pita(atas, tengah, n)}" fill="${warna}" opacity=".2"/>
    <path d="${jalur(tengah, n)}" fill="none" stroke="${warna}" stroke-width="2.5" stroke-linejoin="round"/>
    ${s.uji.map((v, i) => `<circle cx="${x(n + i)}" cy="${y(v)}" r="4.5" fill="${s.habis[i] ? "#fff" : "#16243a"}" stroke="${s.habis[i] ? "#16243a" : "#fff"}" stroke-width="2"/>`).join("")}
    <line id="silang" y1="${a.t}" y2="${T - a.b}" stroke="#16243a" visibility="hidden"/></svg><div class="petunjuk" hidden></div>`;
  letakTitik = { s, m, n, N, L, a, x };
  $("ket-riwayat").textContent = {
    utama: "Model utama belajar dari penjualan yang sudah ditambah taksiran penjualan yang hilang saat stok habis (area biru muda), lalu memprakirakan 7 hari berikutnya.",
    mentah: "Model mentah belajar langsung dari penjualan tercatat. Hari yang kehabisan stok terlihat seperti hari sepi.",
    acuan: "Aturan sederhana mengambil kuantil dari penjualan 28 hari terakhir, jadi sarannya sama setiap hari.",
  }[m];
  const kunci = [[`<i class="garis" style="background:#51607a"></i>`, "Penjualan tercatat"]];
  if (m === "utama") kunci.push([`<i style="background:var(--utama);opacity:.3"></i>`, "Taksiran penjualan yang hilang"]);
  kunci.push([`<i class="garis" style="background:${warna}"></i>`, "Prakiraan tengah"],
    [`<i style="background:${warna};opacity:.2"></i>`, "Rentang kuantil 50-90%"],
    [`<i class="titik"></i>`, "Penjualan minggu uji"], [`<i class="titik kosong"></i>`, "Penjualan minggu uji, stok sempat habis"]);
  $("kunci-grafik").innerHTML = kunci.map(([i, t]) => `<li>${i}${t}</li>`).join("");
}

function tunjuk(e) {
  if (!letakTitik) return;
  const { s, m, n, N, L, a, x } = letakTitik, svg = $("grafik").querySelector("svg"), kotak = svg.getBoundingClientRect();
  const px = (e.clientX - kotak.left) * L / kotak.width;
  const i = Math.max(0, Math.min(N - 1, Math.round((px - a.l) / (L - a.l - a.r) * (N - 1))));
  const garis = $("silang"), p = $("grafik").querySelector(".petunjuk");
  garis.setAttribute("x1", x(i)); garis.setAttribute("x2", x(i)); garis.setAttribute("visibility", "visible");
  const isi = [`<b>${tgl(tanggal(D.mulai, i))}</b>`];
  if (i < n) {
    isi.push(`Tercatat ${angka(s.catat[i], 2)}`);
    if (m === "utama" && s.pulih[i] - s.catat[i] > 0.005) isi.push(`Dipulihkan ${angka(s.pulih[i], 2)}`);
  } else {
    const j = i - n;
    isi.push(`Prakiraan ${angka(s[m][j][0], 2)} s.d. ${angka(s[m][j][4], 2)}`, `Tercatat ${angka(s.uji[j], 2)}`);
    if (s.habis[j]) isi.push(`Stok habis ${s.habis[j]} jam`);
  }
  p.innerHTML = isi.join("<br>"); p.hidden = false;
  const kiri = 10 + x(i) * kotak.width / L;
  p.style.left = `${kiri > kotak.width / 2 ? kiri - p.offsetWidth - 10 : kiri + 10}px`;
}
function sembunyi() {
  $("silang")?.setAttribute("visibility", "hidden");
  const p = $("grafik").querySelector(".petunjuk"); if (p) p.hidden = true;
}

function gambarTabel({ s, cu, co }) {
  const q = tingkatAman(cu, co);
  $("tabel").innerHTML = `<thead><tr><th scope="col">Tanggal</th>${Object.values(NAMA).map(v => `<th scope="col">${v}</th>`).join("")}<th scope="col">Terjual</th><th scope="col">Jam habis</th></tr></thead><tbody>` +
    s.uji.map((v, i) => `<tr><td>${tgl(tanggal(D.awal_uji, i))}</td>${Object.keys(NAMA).map(k => `<td>${angka(saranStok(s[k][i], q), 2)}</td>`).join("")}<td>${angka(v, 2)}</td><td>${s.habis[i]}</td></tr>`).join("") + "</tbody>";
}

const banding = (a, b) => {
  const p = 100 * (1 - a / b);
  return Math.abs(p) < 0.05 ? "sama dengan" : `${angka(Math.abs(p))}% lebih ${p > 0 ? "murah" : "mahal"} daripada`;
};
function gambarUji({ cu, co }) {
  const dunia = {
    nyata: ["Hari nyata", `49.819 deret toko-produk, dinilai pada ${angka(D.dinilai.nyata, 0)}% hari uji yang stoknya lengkap.`],
    buatan: ["Stok habis buatan", `Riwayat 12.000 deret dibatasi dengan sengaja, lalu dinilai pada ${angka(D.dinilai.buatan, 0)}% hari uji yang stoknya lengkap.`],
  };
  const b = Object.fromEntries(Object.keys(dunia).map(d => [d, Object.fromEntries(Object.keys(NAMA).map(m => [m, biayaUji(d, m, cu, co)]))]));
  const porsi = (d, m, k) => interpolasi(D.kurva[d][m][k], D.kisi, tingkatAman(cu, co));
  const maks = Math.max(...Object.values(b).flatMap(o => Object.values(o)));
  $("ket-uji").textContent = `Biaya salah stok per unit permintaan, dengan rugi kehabisan ${rupiah(cu)} dan rugi terbuang ${rupiah(co)}. Terlayani dan sisa dihitung terhadap permintaan. Geser kedua biaya di atas untuk melihat perubahannya.`;
  $("batang").innerHTML = Object.entries(dunia).map(([d, [judul, ket]]) => `<div class="batang"><h3>${judul}</h3><p>${ket}</p>
    ${Object.keys(NAMA).map(m => `<div class="baris"><span>${NAMA[m]}</span><span class="jalur"><i style="width:calc((100% - 84px) * ${b[d][m] / maks});background:var(--${m})"></i><b>${rupiah(b[d][m])}</b></span><small>terlayani ${angka(100 * (1 - porsi(d, m, "kurang")))}%, sisa ${angka(100 * porsi(d, m, "lebih"))}%</small></div>`).join("")}
    <p style="margin:16px 0 0">Model utama ${banding(b[d].utama, b[d].acuan)} aturan sederhana dan ${banding(b[d].utama, b[d].mentah)} model mentah.</p></div>`).join("");
}

function gambarTetap() {
  const h = D.hemat.nyata.acuan, [validasi, gladi, akhir] = D.masa;
  $("hemat").textContent = `Ukuran utama ditetapkan sebelum data uji dibuka: rata-rata lima tingkat aman pada hari nyata. Hasilnya, model utama ${angka(h[0])}% lebih murah daripada aturan sederhana (selang 95%: ${angka(h[1])} sampai ${angka(h[2])}%). Sebesar ${angka(D.puncak.andil)}% dari penghematan itu berasal dari satu hari yang sangat ramai, Minggu 30 Juni. Tanpa hari itu, keunggulannya ${angka(D.puncak.tanpa)}%.`;
  $("masa").textContent = `Terhadap model mentah, hasilnya berubah antarminggu: model utama ${angka(validasi)}% lebih murah saat validasi, ${angka(-gladi)}% lebih mahal saat per\u00ADcoba\u00ADan 12-18 Juni, dan ${angka(-akhir)}% lebih mahal saat uji akhir.`;
  const nama = { mentah: "Model mentah", utama: "Model utama", asli: "Belajar dari permintaan asli" };
  $("simulasi").innerHTML = `<h3>Biaya pada simulasi, model mentah = 100</h3>` +
    [["lengkap", "Jika hanya hari stok lengkap yang dinilai"], ["semua", "Jika semua hari dinilai"]].map(([k, judul]) => {
      const nilai = { mentah: 100, utama: 100 - D.simulasi[k].utama, asli: 100 - D.simulasi[k].asli };
      return `<div class="kel"><h4>${judul}</h4>${Object.keys(nama).map(m => `<div class="baris"><span>${nama[m]}</span><span class="jalur"><i style="width:calc((100% - 64px) * ${nilai[m] / 125});background:var(--${m})"></i><b>${angka(nilai[m], m === "mentah" ? 0 : 1)}</b></span></div>`).join("")}</div>`;
    }).join("");
}

function perbarui() {
  const p = pilihan();
  document.documentElement.style.setProperty("--model", `var(--${p.m})`);
  gambarTingkat(p); gambarRak(p); gambarRiwayat(p); gambarTabel(p); gambarUji(p);
}

$("deret").innerHTML = LAPIS.map((nama, k) => `<optgroup label="${nama}">${D.deret.map((s, i) => [s, i]).filter(([s]) => s.lapis === k)
  .map(([s, i]) => `<option value="${i}">Toko ${s.toko}, produk ${s.produk}</option>`).join("")}</optgroup>`).join("");
$("deret").value = D.deret.findIndex(s => s.lapis === 4);
$("kendali").addEventListener("input", perbarui);
$("kendali").addEventListener("submit", e => e.preventDefault());
$("acak").addEventListener("click", () => { $("deret").value = Math.floor(Math.random() * D.deret.length); perbarui(); });
$("grafik").addEventListener("pointermove", tunjuk);
$("grafik").addEventListener("pointerdown", tunjuk);
$("grafik").addEventListener("pointerleave", sembunyi);
let lebar = 0;
new ResizeObserver(() => { const l = $("grafik").clientWidth; if (l !== lebar) { lebar = l; gambarRiwayat(pilihan()); } }).observe($("grafik"));
gambarTetap();
perbarui();
