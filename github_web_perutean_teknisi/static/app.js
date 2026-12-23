var warnaTeknisi = [
  "#dc2626", "#2563eb", "#16a34a", "#9333ea", "#ea580c",
  "#0d9488", "#db2777", "#4f46e5", "#ca8a04", "#0284c7"
];

var modeServer = true;
var peta = null;
var layerRute = null;
var pinSementara = null;
var dataTiket = null;
var hasilRute = null;
var teknisiTampil = new Set();
var modeKlik = "none";
var grafikJarak = null;
var grafikJumlah = null;

function tampilNotif(pesan) {
  var el = document.getElementById("toast");
  el.textContent = pesan;
  el.classList.add("show");
  setTimeout(function () {
    el.classList.remove("show");
  }, 2600);
}

function tampilLoading(aktif, pesan) {
  var overlay = document.getElementById("loading");
  document.getElementById("loading-text").textContent = pesan || "Menyusun pembagian tugas & rute teknisi...";
  overlay.classList.toggle("show", aktif);
}

function ambilParameterKontrol() {
  var rawNama = document.getElementById("input-names").value.trim();
  var daftarNama = rawNama ? rawNama.split(",").map(function (s) { return s.trim(); }).filter(Boolean) : [];
  return {
    k: parseInt(document.getElementById("input-k").value, 10),
    depot_lat: parseFloat(document.getElementById("input-lat").value) || -6.9140,
    depot_lon: parseFloat(document.getElementById("input-lon").value) || 107.6550,
    tech_names: daftarNama.length ? daftarNama : null
  };
}

function ubahModeKlik(mode) {
  modeKlik = modeKlik === mode ? "none" : mode;
  document.getElementById("btn-pick-ticket").classList.toggle("active-pick", modeKlik === "ticket");
  document.getElementById("btn-pick-depot").classList.toggle("active-pick", modeKlik === "depot");

  var pill = document.getElementById("pick-status-pill");
  if (modeKlik === "ticket") {
    pill.textContent = "Mode Peta: Klik untuk Isi Koordinat Tiket";
    pill.style.background = "#dbeafe";
    pill.style.color = "#1e40af";
  } else if (modeKlik === "depot") {
    pill.textContent = "Mode Peta: Klik untuk Set Titik STO";
    pill.style.background = "#fef3c7";
    pill.style.color = "#92400e";
  } else {
    pill.textContent = "Mode Peta: Lihat Info Tiket";
    pill.style.background = "#f1f5f9";
    pill.style.color = "#334155";
  }
}

function siapkanPeta() {
  peta = L.map("map").setView([-6.9140, 107.6550], 12);
  var osm = L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; OpenStreetMap"
  }).addTo(peta);

  var satelit = L.tileLayer(
    "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    { maxZoom: 19, attribution: "&copy; Esri" }
  );

  L.control.layers({ "Peta Jalan (OSM)": osm, "Citra Satelit": satelit }).addTo(peta);
  layerRute = L.layerGroup().addTo(peta);

  peta.on("click", function (e) {
    var lat = Number(e.latlng.lat.toFixed(6));
    var lon = Number(e.latlng.lng.toFixed(6));

    if (modeKlik === "ticket") {
      document.getElementById("m-lat").value = lat;
      document.getElementById("m-lon").value = lon;
      if (pinSementara) peta.removeLayer(pinSementara);
      pinSementara = L.marker([lat, lon]).addTo(peta).bindPopup("Titik Dipilih: " + lat + ", " + lon).openPopup();
      tampilNotif("Koordinat tiket diisi: " + lat + ", " + lon);
      ubahModeKlik("none");
    } else if (modeKlik === "depot") {
      document.getElementById("input-lat").value = lat;
      document.getElementById("input-lon").value = lon;
      document.getElementById("depot-badge").textContent = "STO: " + lat.toFixed(4) + ", " + lon.toFixed(4);
      tampilNotif("Koordinat STO diubah ke " + lat + ", " + lon);
      ubahModeKlik("none");
      muatDaftarTiket();
    }
  });
}

function updateInfoKuota(totalTiket) {
  var k = parseInt(document.getElementById("input-k").value, 10);
  document.getElementById("val-k").textContent = k + " orang";
  if (!totalTiket) {
    document.getElementById("quota-info").innerHTML = "Belum ada tiket aktif.";
    return;
  }
  var minT = Math.floor(totalTiket / k);
  var maxT = Math.ceil(totalTiket / k);
  if (minT === maxT) {
    document.getElementById("quota-info").innerHTML = "Pembagian beban: <strong>" + minT + " tiket / teknisi</strong>";
  } else {
    document.getElementById("quota-info").innerHTML = "Pembagian beban: <strong>" + minT + "&ndash;" + maxT + " tiket / teknisi</strong>";
  }
}

function tampilkanDataTiket(data) {
  dataTiket = data;
  document.getElementById("dataset-badge").textContent = "Tiket Aktif: " + data.total_tickets + " Tiket";
  document.getElementById("queue-count").textContent = String(data.total_tickets);
  document.getElementById("dataset-stats-box").innerHTML =
    "<div><strong>" + data.dataset_name + "</strong></div>" +
    "<div>Total: " + data.total_tickets + " tiket (" + data.unique_coords + " lokasi unik)</div>" +
    "<div>Rata-rata ke STO: " + data.avg_dist_km + " km | Terjauh: " + data.max_dist_km + " km</div>";
  updateInfoKuota(data.total_tickets);
  isiTabelAntrean();
}

async function muatDaftarTiket() {
  var p = ambilParameterKontrol();
  if (modeServer) {
    try {
      var res = await fetch("./api/tickets?depot_lat=" + p.depot_lat + "&depot_lon=" + p.depot_lon);
      var ct = (res.headers.get("content-type") || "").toLowerCase();
      if (res.ok && ct.indexOf("application/json") !== -1) {
        var data = await res.json();
        tampilkanDataTiket(data);
        if (!hasilRute) gambarPinAwal();
        return;
      }
    } catch (e) {
      // otomatis pindah ke mode browser jika tidak ada backend Python (GitHub Pages)
    }
    modeServer = false;
  }

  var ringkas = stateBrowser.tickets.length
    ? ringkasanBrowser([p.depot_lat, p.depot_lon])
    : await muatContohCsvBrowser();
  if (stateBrowser.tickets.length) {
    ringkas = ringkasanBrowser([p.depot_lat, p.depot_lon]);
  }
  tampilkanDataTiket(ringkas);
  if (!hasilRute) gambarPinAwal();
}

function buatIkonSTO() {
  return L.divIcon({
    className: "depot-marker",
    html: '<div style="background:#0f172a;color:#fff;border:2px solid #facc15;border-radius:50%;width:28px;height:28px;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:13px;box-shadow:0 3px 8px rgba(0,0,0,0.4);">&#9733;</div>',
    iconSize: [28, 28],
    iconAnchor: [14, 14]
  });
}

function gambarPinAwal() {
  if (!peta || !dataTiket) return;
  layerRute.clearLayers();
  var sto = dataTiket.depot;
  var batas = [sto];

  L.marker(sto, { icon: buatIkonSTO(), zIndexOffset: 1000 })
    .bindPopup("<strong>Kantor STO / Titik Berangkat</strong><br/>" + sto[0].toFixed(5) + ", " + sto[1].toFixed(5))
    .addTo(layerRute);

  dataTiket.tickets.forEach(function (t) {
    batas.push([t.latitude, t.longitude]);
    L.circleMarker([t.latitude, t.longitude], {
      radius: 6,
      fillColor: "#2563eb",
      color: "#fff",
      weight: 1.5,
      fillOpacity: 0.9
    })
      .bindPopup(
        "<strong>" + t.id_tiket + "</strong> (" + t.titik_distribusi + ")<br/>" + t.alamat + "<br/>" +
        '<a href="https://www.google.com/maps?q=' + t.latitude + "," + t.longitude + '" target="_blank">Buka di Google Maps</a>'
      )
      .addTo(layerRute);
  });

  if (batas.length > 1) {
    peta.fitBounds(batas, { padding: [26, 26] });
  } else {
    peta.setView(sto, 13);
  }
}

async function prosesRute() {
  var params = ambilParameterKontrol();
  document.getElementById("depot-badge").textContent = "STO: " + params.depot_lat.toFixed(4) + ", " + params.depot_lon.toFixed(4);
  if (dataTiket && dataTiket.total_tickets === 0) {
    alert("Daftar tiket masih kosong. Tambahkan tiket manual atau muat data terlebih dahulu.");
    return;
  }

  tampilLoading(true, "Menghitung pembagian & urutan rute optimal untuk teknisi...");
  try {
    var data;
    if (modeServer) {
      var res = await fetch("./api/route", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(params)
      });
      data = await res.json();
      if (!res.ok) {
        alert(data.detail || "Gagal menyusun rute teknisi.");
        return;
      }
    } else {
      try {
        data = prosesRuteBrowser(params);
      } catch (err) {
        alert(err.message || "Gagal menyusun rute teknisi.");
        return;
      }
    }
    hasilRute = data;
    teknisiTampil = new Set(hasilRute.routes.map(function (r) { return r.tech_id; }));
    tampilkanHasilRute();
  } finally {
    tampilLoading(false);
  }
}

function tampilkanHasilRute() {
  if (!hasilRute) return;
  var s = hasilRute.summary;
  document.getElementById("kpi-tickets").textContent = s.total_tickets + " tiket";
  document.getElementById("kpi-tickets-sub").textContent = s.k + " teknisi (" + hasilRute.config.quota_label + ")";

  document.getElementById("kpi-total").textContent = s.total_km.toFixed(2) + " km";
  document.getElementById("kpi-total-sub").textContent = "Waktu proses: " + s.runtime_s.toFixed(2) + " detik";

  document.getElementById("kpi-max").textContent = s.max_km.toFixed(2) + " km";
  document.getElementById("kpi-max-sub").textContent = "Rute terpendek: " + s.min_km.toFixed(2) + " km";

  document.getElementById("kpi-avg").textContent = s.avg_km.toFixed(2) + " km";
  document.getElementById("kpi-avg-sub").textContent = "Selisih terjauh–terpendek: " + (s.max_km - s.min_km).toFixed(2) + " km";

  buatTombolFilterTeknisi();
  gambarPetaRute();
  gambarGrafik();
  isiPilihanTeknisi();
  isiTabelJadwal();
  updatePratinjauWA();
}

function buatTombolFilterTeknisi() {
  var bar = document.getElementById("tech-bar");
  bar.innerHTML = "";
  hasilRute.routes.forEach(function (r, idx) {
    var warna = warnaTeknisi[idx % warnaTeknisi.length];
    var tombol = document.createElement("button");
    tombol.type = "button";
    tombol.className = "tech-chip" + (teknisiTampil.has(r.tech_id) ? "" : " inactive");
    tombol.innerHTML = '<span class="tech-dot" style="background:' + warna + '"></span>' + r.tech_name + ": " + r.ticket_count + " tiket (" + r.distance_km.toFixed(2) + " km)";
    tombol.addEventListener("click", function () {
      if (teknisiTampil.has(r.tech_id)) {
        if (teknisiTampil.size > 1) teknisiTampil.delete(r.tech_id);
      } else {
        teknisiTampil.add(r.tech_id);
      }
      buatTombolFilterTeknisi();
      gambarPetaRute();
    });
    bar.appendChild(tombol);
  });
}

function gambarPetaRute() {
  if (!peta || !hasilRute) return;
  if (pinSementara) {
    peta.removeLayer(pinSementara);
    pinSementara = null;
  }
  layerRute.clearLayers();
  var sto = hasilRute.config.depot;
  var batas = [sto];

  L.marker(sto, { icon: buatIkonSTO(), zIndexOffset: 1000 })
    .bindPopup("<strong>Kantor STO / Titik Berangkat</strong><br/>" + sto[0].toFixed(5) + ", " + sto[1].toFixed(5))
    .addTo(layerRute);

  hasilRute.routes.forEach(function (r, idx) {
    if (!teknisiTampil.has(r.tech_id)) return;
    var warna = warnaTeknisi[idx % warnaTeknisi.length];
    var koordinatJalur = [sto];
    r.stops.forEach(function (s) {
      koordinatJalur.push([s.latitude, s.longitude]);
    });
    koordinatJalur.push(sto);
    koordinatJalur.forEach(function (pt) { batas.push(pt); });

    L.polyline(koordinatJalur, { color: warna, weight: 3.3, opacity: 0.8 }).addTo(layerRute);

    r.stops.forEach(function (s) {
      L.circleMarker([s.latitude, s.longitude], {
        radius: 6.5,
        fillColor: warna,
        color: "#ffffff",
        weight: 1.8,
        fillOpacity: 0.94
      })
        .bindPopup(
          '<div style="font-size:12.5px;min-width:215px;">' +
            '<div style="font-weight:800;color:' + warna + ';margin-bottom:4px;">' + r.tech_name + " &bull; Kunjungan #" + s.seq + "</div>" +
            "<div><strong>ID Tiket:</strong> " + s.id_tiket + "</div>" +
            "<div><strong>ODP:</strong> " + s.titik_distribusi + "</div>" +
            "<div><strong>Alamat:</strong> " + s.alamat + "</div>" +
            "<div><strong>Jarak dari STO:</strong> " + s.jarak_depot_km + " km</div>" +
            '<div style="margin-top:6px;"><a href="' + s.maps_url + '" target="_blank" style="display:inline-block;background:#0f172a;color:#fff;padding:4px 9px;border-radius:6px;text-decoration:none;font-weight:700;font-size:11.5px;">Buka di Google Maps</a></div>' +
          "</div>"
        )
        .addTo(layerRute);
    });
  });

  if (batas.length > 1) {
    peta.fitBounds(batas, { padding: [26, 26] });
  }
}

function isiTabelAntrean() {
  if (!dataTiket) return;
  var cari = document.getElementById("search-queue").value.trim().toLowerCase();
  var tbody = document.querySelector("#tbl-queue tbody");
  tbody.innerHTML = "";

  var baris = dataTiket.tickets.filter(function (t) {
    if (!cari) return true;
    return (t.id_tiket + " " + t.titik_distribusi + " " + t.alamat).toLowerCase().includes(cari);
  });

  if (!baris.length) {
    tbody.innerHTML = '<tr><td colspan="8" style="text-align:center;color:#64748b;">Belum ada tiket pada daftar. Tambahkan lewat form manual atau paste massal di atas.</td></tr>';
    return;
  }

  baris.forEach(function (t) {
    var tr = document.createElement("tr");
    tr.innerHTML =
      '<td class="nowrap">' + t.index_1based + "</td>" +
      '<td class="nowrap"><strong>' + t.id_tiket + "</strong></td>" +
      '<td class="nowrap">' + t.titik_distribusi + "</td>" +
      "<td>" + t.alamat + "</td>" +
      '<td class="nowrap">' + t.latitude.toFixed(5) + "</td>" +
      '<td class="nowrap">' + t.longitude.toFixed(5) + "</td>" +
      '<td class="nowrap">' + t.jarak_depot_km.toFixed(2) + " km</td>" +
      '<td class="nowrap"><button type="button" class="btn btn-danger-soft btn-sm btn-del-row" data-idx="' + t.index_1based + '">Hapus</button></td>';
    tbody.appendChild(tr);
  });

  tbody.querySelectorAll(".btn-del-row").forEach(function (btn) {
    btn.addEventListener("click", async function () {
      var idx = parseInt(btn.dataset.idx, 10);
      if (modeServer) {
        var res = await fetch("./api/tickets/" + idx, { method: "DELETE" });
        if (res.ok) {
          var data = await res.json();
          hasilRute = null;
          tampilkanDataTiket(data);
          gambarPinAwal();
          tampilNotif("Tiket dihapus dari antrean.");
        }
      } else {
        stateBrowser.tickets.splice(idx - 1, 1);
        hasilRute = null;
        tampilkanDataTiket(ringkasanBrowser());
        gambarPinAwal();
        tampilNotif("Tiket dihapus dari antrean.");
      }
    });
  });
}

function gambarGrafik() {
  if (!hasilRute) return;
  var label = hasilRute.routes.map(function (r) { return r.tech_name; });
  var jarak = hasilRute.routes.map(function (r) { return r.distance_km; });
  var jumlah = hasilRute.routes.map(function (r) { return r.ticket_count; });
  var warna = hasilRute.routes.map(function (_, idx) { return warnaTeknisi[idx % warnaTeknisi.length]; });

  if (grafikJarak) grafikJarak.destroy();
  grafikJarak = new Chart(document.getElementById("chart-tech-dist"), {
    type: "bar",
    data: {
      labels: label,
      datasets: [{ label: "Jarak Rute (km)", data: jarak, backgroundColor: warna }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: { y: { beginAtZero: true, title: { display: true, text: "Kilometer (km)" } } }
    }
  });

  if (grafikJumlah) grafikJumlah.destroy();
  grafikJumlah = new Chart(document.getElementById("chart-tech-count"), {
    type: "bar",
    data: {
      labels: label,
      datasets: [{ label: "Jumlah Tiket", data: jumlah, backgroundColor: "#0f172a" }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: { y: { beginAtZero: true, ticks: { stepSize: 1 }, title: { display: true, text: "Jumlah Tiket" } } }
    }
  });
}

function isiPilihanTeknisi() {
  var sel = document.getElementById("filter-tech");
  var sebelumnya = sel.value;
  sel.innerHTML = '<option value="all">Semua Teknisi</option>';
  hasilRute.routes.forEach(function (r) {
    var opt = document.createElement("option");
    opt.value = String(r.tech_id);
    opt.textContent = r.tech_name + " (" + r.ticket_count + " tiket • " + r.distance_km.toFixed(2) + " km)";
    sel.appendChild(opt);
  });
  for (var i = 0; i < sel.options.length; i++) {
    if (sel.options[i].value === sebelumnya) {
      sel.value = sebelumnya;
      break;
    }
  }
}

function updatePratinjauWA() {
  var box = document.getElementById("wa-preview");
  if (!hasilRute || !hasilRute.routes.length) {
    box.textContent = "Belum ada rute tersusun.";
    return;
  }
  var val = document.getElementById("filter-tech").value;
  if (val === "all") {
    box.textContent = hasilRute.routes.map(function (r) { return r.wa_message; }).join("\n\n--------------------\n\n");
  } else {
    var ketemu = hasilRute.routes.find(function (r) { return String(r.tech_id) === val; });
    box.textContent = ketemu ? ketemu.wa_message : "";
  }
}

function isiTabelJadwal() {
  if (!hasilRute) return;
  var val = document.getElementById("filter-tech").value;
  var cari = document.getElementById("search-ticket").value.trim().toLowerCase();
  var tbody = document.querySelector("#tbl-routes tbody");
  tbody.innerHTML = "";

  hasilRute.routes.forEach(function (r) {
    if (val !== "all" && String(r.tech_id) !== val) return;
    r.stops.forEach(function (s) {
      var gabung = (s.id_tiket + " " + s.titik_distribusi + " " + s.alamat).toLowerCase();
      if (cari && !gabung.includes(cari)) return;
      var tr = document.createElement("tr");
      tr.innerHTML =
        '<td class="nowrap"><strong>' + r.tech_name + "</strong></td>" +
        '<td class="nowrap">#' + s.seq + "</td>" +
        '<td class="nowrap">' + s.id_tiket + "</td>" +
        '<td class="nowrap">' + s.titik_distribusi + "</td>" +
        "<td>" + s.alamat + "</td>" +
        '<td class="nowrap">' + s.latitude.toFixed(5) + ", " + s.longitude.toFixed(5) + "</td>" +
        '<td class="nowrap">' + s.jarak_depot_km.toFixed(2) + " km</td>" +
        '<td class="nowrap"><a href="' + s.maps_url + '" target="_blank" class="btn btn-outline btn-sm">Maps</a></td>';
      tbody.appendChild(tr);
    });
  });
}

document.addEventListener("DOMContentLoaded", async function () {
  siapkanPeta();

  document.querySelectorAll(".tab-btn").forEach(function (btn) {
    btn.addEventListener("click", function () {
      document.querySelectorAll(".tab-btn").forEach(function (b) { b.classList.remove("active"); });
      document.querySelectorAll(".tab-panel").forEach(function (p) { p.classList.remove("active"); });
      btn.classList.add("active");
      document.getElementById(btn.dataset.tab).classList.add("active");
      if (btn.dataset.tab === "tab-map" && peta) {
        setTimeout(function () { peta.invalidateSize(); }, 120);
      } else if (btn.dataset.tab === "tab-schedule") {
        setTimeout(function () {
          if (grafikJarak) grafikJarak.resize();
          if (grafikJumlah) grafikJumlah.resize();
        }, 80);
      }
    });
  });

  document.getElementById("btn-pick-ticket").addEventListener("click", function () {
    document.querySelector('[data-tab="tab-map"]').click();
    ubahModeKlik("ticket");
  });
  document.getElementById("btn-pick-depot").addEventListener("click", function () {
    document.querySelector('[data-tab="tab-map"]').click();
    ubahModeKlik("depot");
  });

  document.getElementById("input-k").addEventListener("input", function () {
    updateInfoKuota(dataTiket ? dataTiket.total_tickets : 0);
  });

  document.getElementById("btn-add-manual").addEventListener("click", async function () {
    var lat = parseFloat(document.getElementById("m-lat").value);
    var lon = parseFloat(document.getElementById("m-lon").value);
    if (Number.isNaN(lat) || Number.isNaN(lon)) {
      alert("Isi Latitude dan Longitude yang valid (atau ambil lewat Klik Peta).");
      return;
    }
    var payload = {
      id_tiket: document.getElementById("m-id").value,
      titik_distribusi: document.getElementById("m-odp").value || "-",
      alamat: document.getElementById("m-addr").value || "-",
      latitude: lat,
      longitude: lon
    };
    var data;
    if (modeServer) {
      var res = await fetch("./api/tickets/add", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      data = await res.json();
      if (!res.ok) {
        alert(data.detail || "Gagal menambah tiket.");
        return;
      }
    } else {
      if (lat < -90 || lat > 90 || lon < -180 || lon > 180) {
        alert("Koordinat latitude/longitude di luar jangkauan valid.");
        return;
      }
      stateBrowser.tickets.push(payload);
      if (stateBrowser.dataset_name.indexOf("Daftar Kosong") === 0) {
        stateBrowser.dataset_name = "Input Manual Koorlap";
      }
      data = ringkasanBrowser();
    }
    hasilRute = null;
    tampilkanDataTiket(data);
    gambarPinAwal();
    document.getElementById("m-id").value = "";
    document.getElementById("m-odp").value = "";
    document.getElementById("m-addr").value = "";
    document.getElementById("m-lat").value = "";
    document.getElementById("m-lon").value = "";
    tampilNotif("Tiket baru ditambahkan ke antrean!");
  });

  async function kirimMassal(langsungRute) {
    var teks = document.getElementById("bulk-textarea").value.trim();
    if (!teks) {
      alert("Tempelkan minimal 1 baris koordinat di kotak input massal.");
      return;
    }
    var data;
    if (modeServer) {
      var res = await fetch("./api/tickets/bulk", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ raw_text: teks })
      });
      data = await res.json();
      if (!res.ok) {
        alert(data.detail || "Gagal memproses baris koordinat.");
        return;
      }
    } else {
      try {
        data = parseInputMassalBrowser(teks);
      } catch (err) {
        alert(err.message || "Gagal memproses baris koordinat.");
        return;
      }
    }
    hasilRute = null;
    tampilkanDataTiket(data);
    gambarPinAwal();
    document.getElementById("bulk-textarea").value = "";
    tampilNotif(data.added_count + " tiket berhasil ditambahkan!");
    if (langsungRute) {
      document.querySelector('[data-tab="tab-map"]').click();
      await prosesRute();
    }
  }

  document.getElementById("btn-bulk-add").addEventListener("click", function () { kirimMassal(false); });
  document.getElementById("btn-bulk-route").addEventListener("click", function () { kirimMassal(true); });

  async function kosongkanSemua() {
    var data;
    if (modeServer) {
      var res = await fetch("./api/tickets/clear", { method: "POST" });
      data = await res.json();
    } else {
      stateBrowser.tickets = [];
      stateBrowser.dataset_name = "Daftar Kosong (Siap Input Manual)";
      data = ringkasanBrowser();
    }
    hasilRute = null;
    tampilkanDataTiket(data);
    gambarPinAwal();
    document.getElementById("kpi-tickets").textContent = "0 tiket";
    document.getElementById("kpi-total").textContent = "0.00 km";
    document.getElementById("kpi-max").textContent = "0.00 km";
    document.getElementById("kpi-avg").textContent = "0.00 km";
    document.getElementById("tech-bar").innerHTML = "";
    document.querySelector("#tbl-routes tbody").innerHTML = "";
    document.getElementById("wa-preview").textContent = "Daftar kosong. Tambahkan tiket manual untuk mulai merutekan.";
    tampilNotif("Daftar tiket dikosongkan. Siap untuk input manual baru.");
  }

  document.getElementById("btn-clear-all").addEventListener("click", kosongkanSemua);
  document.getElementById("btn-tab-clear").addEventListener("click", kosongkanSemua);

  document.getElementById("btn-load-sample").addEventListener("click", async function () {
    tampilLoading(true, "Memuat data simulasi Kota Bandung...");
    try {
      var data;
      if (modeServer) {
        var res = await fetch("./api/tickets/load-sample", { method: "POST" });
        data = await res.json();
      } else {
        data = await muatContohCsvBrowser();
      }
      hasilRute = null;
      tampilkanDataTiket(data);
      await prosesRute();
    } finally {
      tampilLoading(false);
    }
  });

  document.getElementById("btn-upload").addEventListener("click", async function () {
    var inp = document.getElementById("file-upload");
    if (!inp.files.length) {
      alert("Pilih file .csv atau .xlsx terlebih dahulu.");
      return;
    }
    var berkas = inp.files[0];
    tampilLoading(true, "Memuat daftar tiket dari file...");
    try {
      var data;
      if (modeServer) {
        var fd = new FormData();
        fd.append("file", berkas);
        var res = await fetch("./api/tickets/upload", { method: "POST", body: fd });
        data = await res.json();
        if (!res.ok) {
          alert(data.detail || "Gagal memuat file.");
          return;
        }
      } else {
        var nama = berkas.name.toLowerCase();
        var daftar;
        if (nama.endsWith(".xlsx") || nama.endsWith(".xls")) {
          if (typeof XLSX === "undefined") {
            alert("Pustaka pembaca Excel belum termuat. Gunakan file .csv atau cek koneksi internet.");
            return;
          }
          var buf = await berkas.arrayBuffer();
          var wb = XLSX.read(buf, { type: "array" });
          var sheet = wb.Sheets[wb.SheetNames[0]];
          var objs = XLSX.utils.sheet_to_json(sheet);
          daftar = parseTabelKeTiketJS(objs);
        } else {
          var txt = await berkas.text();
          daftar = parseCsvTextJS(txt);
        }
        stateBrowser.tickets = daftar;
        stateBrowser.dataset_name = berkas.name;
        data = ringkasanBrowser();
      }
      hasilRute = null;
      tampilkanDataTiket(data);
      await prosesRute();
    } catch (err) {
      alert(err.message || "Gagal membaca berkas.");
    } finally {
      tampilLoading(false);
    }
  });

  document.getElementById("btn-run-top").addEventListener("click", prosesRute);
  document.getElementById("btn-run-side").addEventListener("click", prosesRute);
  document.getElementById("search-queue").addEventListener("input", isiTabelAntrean);
  document.getElementById("filter-tech").addEventListener("change", function () {
    isiTabelJadwal();
    updatePratinjauWA();
  });
  document.getElementById("search-ticket").addEventListener("input", isiTabelJadwal);

  document.getElementById("btn-copy-wa").addEventListener("click", async function () {
    var teks = document.getElementById("wa-preview").textContent;
    try {
      await navigator.clipboard.writeText(teks);
      tampilNotif("Teks penugasan WhatsApp berhasil disalin!");
    } catch (err) {
      tampilNotif("Silakan salin manual dari kotak Pratinjau WhatsApp.");
    }
  });

  document.getElementById("btn-export-csv").addEventListener("click", function () {
    var t = document.getElementById("filter-tech").value;
    if (modeServer) {
      var qs = t !== "all" ? "?tech_id=" + encodeURIComponent(t) : "";
      window.location.href = "./api/export/csv" + qs;
      return;
    }
    if (!hasilRute) return;
    var rows = ["Teknisi,Total_Jarak_Teknisi_km,Urutan_Kunjungan,ID_Tiket,ODP,Alamat,Latitude,Longitude,Jarak_STO_km,Google_Maps"];
    hasilRute.routes.forEach(function (r) {
      if (t !== "all" && String(r.tech_id) !== t) return;
      r.stops.forEach(function (s) {
        var esc = function (v) { return '"' + String(v).replace(/"/g, '""') + '"'; };
        rows.push([
          esc(r.tech_name), r.distance_km, s.seq, esc(s.id_tiket),
          esc(s.titik_distribusi), esc(s.alamat), s.latitude, s.longitude, s.jarak_depot_km, esc(s.maps_url)
        ].join(","));
      });
    });
    unduhBlob("jadwal_rute_teknisi.csv", rows.join("\r\n"), "text/csv;charset=utf-8;");
  });

  document.getElementById("btn-export-json").addEventListener("click", function () {
    var t = document.getElementById("filter-tech").value;
    if (modeServer) {
      var qs = t !== "all" ? "?tech_id=" + encodeURIComponent(t) : "";
      window.location.href = "./api/export/json" + qs;
      return;
    }
    if (!hasilRute) return;
    var routes = hasilRute.routes.filter(function (r) {
      return t === "all" || String(r.tech_id) === t;
    });
    var payload = {
      dataset: hasilRute.dataset_name,
      config: hasilRute.config,
      summary: hasilRute.summary,
      routes: routes
    };
    unduhBlob("jadwal_rute_teknisi.json", JSON.stringify(payload, null, 2), "application/json");
  });

  await muatDaftarTiket();
  await prosesRute();
});
