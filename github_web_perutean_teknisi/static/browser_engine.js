var DATA_SIMULASI_BAWAAN = [
  { id_tiket: "WO-SIM-001", titik_distribusi: "ODP-SIM-A01", alamat: "Jl. Cicaheum Raya Simulasi No. 1 Bandung", latitude: -6.9052, longitude: 107.6514 },
  { id_tiket: "WO-SIM-002", titik_distribusi: "ODP-SIM-A02", alamat: "Jl. Antapani Tengah Simulasi No. 2 Bandung", latitude: -6.9178, longitude: 107.6621 },
  { id_tiket: "WO-SIM-003", titik_distribusi: "ODP-SIM-A03", alamat: "Jl. Padasuka Simulasi No. 3 Bandung", latitude: -6.9019, longitude: 107.6462 },
  { id_tiket: "WO-SIM-004", titik_distribusi: "ODP-SIM-B01", alamat: "Jl. Kiaracondong Simulasi No. 4 Bandung", latitude: -6.9246, longitude: 107.6479 },
  { id_tiket: "WO-SIM-005", titik_distribusi: "ODP-SIM-B02", alamat: "Jl. Arcamanik Simulasi No. 5 Bandung", latitude: -6.9115, longitude: 107.6745 },
  { id_tiket: "WO-SIM-006", titik_distribusi: "ODP-SIM-B03", alamat: "Jl. Mandalajati Simulasi No. 6 Bandung", latitude: -6.8942, longitude: 107.6668 },
  { id_tiket: "WO-SIM-007", titik_distribusi: "ODP-SIM-C01", alamat: "Jl. Ujungberung Simulasi No. 7 Bandung", latitude: -6.9138, longitude: 107.6912 },
  { id_tiket: "WO-SIM-008", titik_distribusi: "ODP-SIM-C02", alamat: "Jl. Buahbatu Simulasi No. 8 Bandung", latitude: -6.9384, longitude: 107.6589 },
  { id_tiket: "WO-SIM-009", titik_distribusi: "ODP-SIM-C03", alamat: "Jl. Cicadas Barat Simulasi No. 9 Bandung", latitude: -6.9091, longitude: 107.6412 },
  { id_tiket: "WO-SIM-010", titik_distribusi: "ODP-SIM-D01", alamat: "Jl. Sukamiskin Simulasi No. 10 Bandung", latitude: -6.9073, longitude: 107.6789 },
  { id_tiket: "WO-SIM-011", titik_distribusi: "ODP-SIM-D02", alamat: "Jl. Turangga Simulasi No. 11 Bandung", latitude: -6.9341, longitude: 107.6324 },
  { id_tiket: "WO-SIM-012", titik_distribusi: "ODP-SIM-D03", alamat: "Jl. Cikutra Simulasi No. 12 Bandung", latitude: -6.8965, longitude: 107.6378 },
  { id_tiket: "WO-SIM-013", titik_distribusi: "ODP-SIM-E01", alamat: "Jl. Suci Simulasi No. 13 Bandung", latitude: -6.8984, longitude: 107.6331 },
  { id_tiket: "WO-SIM-014", titik_distribusi: "ODP-SIM-E02", alamat: "Jl. Terusan Jakarta Simulasi No. 14 Bandung", latitude: -6.9159, longitude: 107.6572 },
  { id_tiket: "WO-SIM-015", titik_distribusi: "ODP-SIM-E03", alamat: "Jl. Binong Jati Simulasi No. 15 Bandung", latitude: -6.9292, longitude: 107.6443 }
];

var stateBrowser = {
  dataset_name: "Data Simulasi Bandung (15 Tiket)",
  depot: [-6.9140, 107.6550],
  tickets: []
};

function hitungJarakKmJS(lat1, lon1, lat2, lon2) {
  var rad = Math.PI / 180;
  var p1 = lat1 * rad;
  var p2 = lat2 * rad;
  var dphi = (lat2 - lat1) * rad;
  var dl = (lon2 - lon1) * rad;
  var a = Math.sin(dphi / 2) * Math.sin(dphi / 2) +
    Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) * Math.sin(dl / 2);
  return 2 * 6371.0 * Math.asin(Math.sqrt(Math.min(1, Math.max(0, a))));
}

function rapikanTiketBrowser(list, depot) {
  var sto = depot || stateBrowser.depot;
  var bersih = [];
  for (var i = 0; i < list.length; i++) {
    var row = list[i];
    var lat = Number(row.latitude);
    var lon = Number(row.longitude);
    if (Number.isNaN(lat) || Number.isNaN(lon)) continue;
    var urut = bersih.length + 1;
    bersih.push({
      index_1based: urut,
      no_tiket: String(urut),
      id_tiket: String(row.id_tiket || "").trim() || ("WO-" + String(urut).padStart(4, "0")),
      titik_distribusi: String(row.titik_distribusi || "").trim() || "-",
      alamat: String(row.alamat || "").trim() || ("Koordinat " + lat.toFixed(5) + ", " + lon.toFixed(5)),
      latitude: lat,
      longitude: lon,
      jarak_depot_km: Number(hitungJarakKmJS(sto[0], sto[1], lat, lon).toFixed(3))
    });
  }
  return bersih;
}

function ringkasanBrowser(depot) {
  if (depot) stateBrowser.depot = [depot[0], depot[1]];
  stateBrowser.tickets = rapikanTiketBrowser(stateBrowser.tickets, stateBrowser.depot);
  var dists = stateBrowser.tickets.map(function (t) { return t.jarak_depot_km; });
  var unik = {};
  stateBrowser.tickets.forEach(function (t) {
    unik[t.latitude.toFixed(6) + "," + t.longitude.toFixed(6)] = true;
  });
  var totalDist = dists.reduce(function (a, b) { return a + b; }, 0);
  return {
    dataset_name: stateBrowser.dataset_name,
    total_tickets: stateBrowser.tickets.length,
    unique_coords: Object.keys(unik).length,
    depot: stateBrowser.depot,
    max_dist_km: dists.length ? Number(Math.max.apply(null, dists).toFixed(2)) : 0,
    avg_dist_km: dists.length ? Number((totalDist / dists.length).toFixed(2)) : 0,
    tickets: stateBrowser.tickets
  };
}

function pecahBarisCsv(line, sep) {
  var out = [];
  var cur = "";
  var inQuote = false;
  for (var i = 0; i < line.length; i++) {
    var ch = line[i];
    if (ch === '"') {
      if (inQuote && line[i + 1] === '"') {
        cur += '"';
        i++;
      } else {
        inQuote = !inQuote;
      }
    } else if (ch === sep && !inQuote) {
      out.push(cur.trim());
      cur = "";
    } else {
      cur += ch;
    }
  }
  out.push(cur.trim());
  return out;
}

function parseTabelKeTiketJS(rowsAsObjects) {
  if (!rowsAsObjects || !rowsAsObjects.length) {
    throw new Error("File kosong atau tidak terbaca.");
  }
  var keys = Object.keys(rowsAsObjects[0]);
  var findCol = function (cands) {
    for (var i = 0; i < cands.length; i++) {
      if (keys.indexOf(cands[i]) !== -1) return cands[i];
    }
    return null;
  };
  var latCol = findCol(["latitude", "lat_clean", "lat", "Latitude"]);
  var lonCol = findCol(["longitude", "lon_clean", "lon", "lng", "Longitude"]);
  if (!latCol || !lonCol) {
    throw new Error("File harus punya kolom latitude/lat dan longitude/lon.");
  }
  var idCol = findCol(["id_tiket", "wo", "ticket_id", "id", "ID_Tiket"]);
  var odpCol = findCol(["titik_distribusi", "odp", "dp", "ODP"]);
  var addrCol = findCol(["alamat", "address", "lokasi", "Alamat"]);

  var parsed = [];
  for (var r = 0; r < rowsAsObjects.length; r++) {
    var item = rowsAsObjects[r];
    var latV = parseFloat(String(item[latCol] || "").replace(",", "."));
    var lonV = parseFloat(String(item[lonCol] || "").replace(",", "."));
    if (Number.isNaN(latV) || Number.isNaN(lonV)) continue;
    parsed.push({
      id_tiket: idCol ? String(item[idCol] || "") : ("WO-" + String(parsed.length + 1).padStart(4, "0")),
      titik_distribusi: odpCol ? String(item[odpCol] || "-") : "-",
      alamat: addrCol ? String(item[addrCol] || "-") : "-",
      latitude: latV,
      longitude: lonV
    });
  }
  if (!parsed.length) throw new Error("Tidak ada baris koordinat yang valid di file.");
  return parsed;
}

function parseCsvTextJS(text) {
  var lines = text.split(/\r?\n/).filter(function (l) { return l.trim().length > 0; });
  if (lines.length < 2) throw new Error("File CSV kosong.");
  var sep = lines[0].indexOf(";") !== -1 && lines[0].indexOf(",") === -1 ? ";" : ",";
  var headers = pecahBarisCsv(lines[0], sep);
  var objs = [];
  for (var i = 1; i < lines.length; i++) {
    var cols = pecahBarisCsv(lines[i], sep);
    var obj = {};
    for (var j = 0; j < headers.length; j++) {
      obj[headers[j]] = cols[j] !== undefined ? cols[j] : "";
    }
    objs.push(obj);
  }
  return parseTabelKeTiketJS(objs);
}

async function muatContohCsvBrowser() {
  try {
    var r = await fetch("./sample_tickets_dummy.csv");
    if (r.ok) {
      var txt = await r.text();
      stateBrowser.tickets = parseCsvTextJS(txt);
      stateBrowser.dataset_name = "Data Simulasi Bandung (15 Tiket)";
      return ringkasanBrowser();
    }
  } catch (e) {
    // pakai data bawaan jika fetch csv diblokir
  }
  stateBrowser.tickets = DATA_SIMULASI_BAWAAN.slice();
  stateBrowser.dataset_name = "Data Simulasi Bandung (15 Tiket)";
  return ringkasanBrowser();
}

function parseInputMassalBrowser(rawText) {
  var lines = rawText.split(/\r?\n/);
  var added = 0;
  for (var i = 0; i < lines.length; i++) {
    var teks = lines[i].trim();
    if (!teks) continue;
    var sep = teks.indexOf("\t") !== -1 ? "\t" : (teks.indexOf(";") !== -1 ? ";" : ",");
    var parts = teks.split(sep).map(function (p) { return p.trim(); });
    var idT = "";
    var odp = "-";
    var addr = "-";
    var latS = "";
    var lonS = "";

    if (parts.length === 2) {
      latS = parts[0]; lonS = parts[1];
    } else if (parts.length === 3) {
      idT = parts[0]; latS = parts[1]; lonS = parts[2];
    } else if (parts.length === 4) {
      idT = parts[0]; odp = parts[1]; latS = parts[2]; lonS = parts[3];
    } else if (parts.length >= 5) {
      idT = parts[0]; odp = parts[1];
      latS = parts[parts.length - 2];
      lonS = parts[parts.length - 1];
      addr = parts.slice(2, parts.length - 2).join(", ").trim() || "-";
    } else {
      throw new Error("Format baris tidak dikenali: " + teks);
    }

    var latV = parseFloat(latS.replace(",", "."));
    var lonV = parseFloat(lonS.replace(",", "."));
    if (Number.isNaN(latV) || Number.isNaN(lonV)) {
      throw new Error("Angka koordinat tidak valid pada baris: " + teks);
    }
    stateBrowser.tickets.push({
      id_tiket: idT,
      titik_distribusi: odp,
      alamat: addr,
      latitude: latV,
      longitude: lonV
    });
    added++;
  }
  if (!added) throw new Error("Belum ada koordinat yang dimasukkan.");
  if (stateBrowser.dataset_name.indexOf("Daftar Kosong") === 0) {
    stateBrowser.dataset_name = "Input Massal Koorlap";
  }
  var res = ringkasanBrowser();
  res.added_count = added;
  return res;
}

function panjangRuteJS(rute, m) {
  if (!rute.length) return 0;
  var d = m[0][rute[0]] + m[rute[rute.length - 1]][0];
  for (var i = 0; i < rute.length - 1; i++) {
    d += m[rute[i]][rute[i + 1]];
  }
  return d;
}

function urutkanTerdekat2OptJS(pts, m) {
  if (pts.length <= 1) return pts.slice();
  var sisa = pts.slice();
  var pos = 0;
  var tour = [];
  while (sisa.length) {
    var bestIdx = 0;
    for (var i = 1; i < sisa.length; i++) {
      if (m[pos][sisa[i]] < m[pos][sisa[bestIdx]]) bestIdx = i;
    }
    pos = sisa[bestIdx];
    tour.push(pos);
    sisa.splice(bestIdx, 1);
  }
  if (tour.length < 3) return tour;
  var p = [0].concat(tour).concat([0]);
  for (var pass = 0; pass < 80; pass++) {
    var changed = false;
    for (var a = 1; a < p.length - 2; a++) {
      for (var b = a + 1; b < p.length - 1; b++) {
        var delta = m[p[a - 1]][p[b]] + m[p[a]][p[b + 1]] - m[p[a - 1]][p[a]] - m[p[b]][p[b + 1]];
        if (delta < -1e-9) {
          var sub = p.slice(a, b + 1).reverse();
          Array.prototype.splice.apply(p, [a, b - a + 1].concat(sub));
          changed = true;
        }
      }
    }
    if (!changed) break;
  }
  return p.slice(1, p.length - 1);
}

function prosesRuteBrowser(params) {
  var mulai = performance.now();
  var k = params.k || 5;
  var sto = [params.depot_lat, params.depot_lon];
  var tickets = rapikanTiketBrowser(stateBrowser.tickets, sto);
  var n = tickets.length;
  if (n === 0) throw new Error("Daftar tiket masih kosong. Tambahkan tiket terlebih dahulu.");
  if (k < 1) throw new Error("Jumlah teknisi minimal 1 orang.");
  if (k > n) throw new Error("Jumlah teknisi (" + k + ") melebihi jumlah tiket (" + n + ").");

  var semua = [sto].concat(tickets.map(function (t) { return [t.latitude, t.longitude]; }));
  var m = [];
  for (var i = 0; i < semua.length; i++) {
    m[i] = [];
    for (var j = 0; j < semua.length; j++) {
      m[i][j] = i === j ? 0 : hitungJarakKmJS(semua[i][0], semua[i][1], semua[j][0], semua[j][1]);
    }
  }

  // kelompokkan sesuai kuota seimbang per teknisi memakai pusat area tersebar
  var minQ = Math.floor(n / k);
  var maxQ = Math.ceil(n / k);
  var pusat = [1];
  while (pusat.length < k) {
    var farIdx = 1;
    var farDist = -1;
    for (var cand = 1; cand <= n; cand++) {
      if (pusat.indexOf(cand) !== -1) continue;
      var minD = Infinity;
      for (var c = 0; c < pusat.length; c++) {
        if (m[cand][pusat[c]] < minD) minD = m[cand][pusat[c]];
      }
      if (minD > farDist) {
        farDist = minD;
        farIdx = cand;
      }
    }
    pusat.push(farIdx);
  }

  var centroid = pusat.map(function (idx) { return [semua[idx][0], semua[idx][1]]; });
  var groups = [];
  for (var iter = 0; iter < 12; iter++) {
    groups = [];
    for (var g = 0; g < k; g++) groups.push([]);
    var order = [];
    for (var pIdx = 1; pIdx <= n; pIdx++) {
      var dList = [];
      for (var ci = 0; ci < k; ci++) {
        dList.push({ ci: ci, d: hitungJarakKmJS(semua[pIdx][0], semua[pIdx][1], centroid[ci][0], centroid[ci][1]) });
      }
      dList.sort(function (x, y) { return x.d - y.d; });
      var margin = dList.length > 1 ? (dList[1].d - dList[0].d) : 0;
      order.push({ pIdx: pIdx, dList: dList, margin: margin });
    }
    order.sort(function (a, b) { return b.margin - a.margin; });
    for (var oi = 0; oi < order.length; oi++) {
      var item = order[oi];
      var chosen = -1;
      for (var di = 0; di < item.dList.length; di++) {
        var cid = item.dList[di].ci;
        if (groups[cid].length < maxQ) {
          chosen = cid;
          break;
        }
      }
      if (chosen === -1) chosen = item.dList[0].ci;
      groups[chosen].push(item.pIdx);
    }
    // pastikan tiap grup minimal minQ
    for (var gi = 0; gi < k; gi++) {
      while (groups[gi].length < minQ) {
        var donor = -1;
        for (var dgi = 0; dgi < k; dgi++) {
          if (groups[dgi].length > minQ) { donor = dgi; break; }
        }
        if (donor === -1) break;
        groups[gi].push(groups[donor].pop());
      }
    }
    for (var uc = 0; uc < k; uc++) {
      if (groups[uc].length) {
        var sLat = 0, sLon = 0;
        for (var ui = 0; ui < groups[uc].length; ui++) {
          sLat += semua[groups[uc][ui]][0];
          sLon += semua[groups[uc][ui]][1];
        }
        centroid[uc] = [sLat / groups[uc].length, sLon / groups[uc].length];
      }
    }
  }

  var rs = groups.map(function (pts) { return urutkanTerdekat2OptJS(pts, m); });

  // penyeimbangan tukar/pindah ringan antarteknisi
  if (k > 1 && n > k) {
    for (var round = 0; round < 3; round++) {
      var improved = false;
      for (var r1 = 0; r1 < k; r1++) {
        for (var r2 = r1 + 1; r2 < k; r2++) {
          for (var i1 = 0; i1 < rs[r1].length; i1++) {
            for (var i2 = 0; i2 < rs[r2].length; i2++) {
              var oldLens = rs.map(function (r) { return panjangRuteJS(r, m); });
              var oldObj = oldLens.reduce(function (a, b) { return a + b; }, 0) + Math.max.apply(null, oldLens);
              var cand1 = rs[r1].slice();
              var cand2 = rs[r2].slice();
              var tmp = cand1[i1];
              cand1[i1] = cand2[i2];
              cand2[i2] = tmp;
              cand1 = urutkanTerdekat2OptJS(cand1, m);
              cand2 = urutkanTerdekat2OptJS(cand2, m);
              var newLens = oldLens.slice();
              newLens[r1] = panjangRuteJS(cand1, m);
              newLens[r2] = panjangRuteJS(cand2, m);
              var newObj = newLens.reduce(function (a, b) { return a + b; }, 0) + Math.max.apply(null, newLens);
              if (newObj < oldObj - 1e-6) {
                rs[r1] = cand1;
                rs[r2] = cand2;
                improved = true;
              }
            }
          }
        }
      }
      if (!improved) break;
    }
  }

  var techNames = [];
  var provided = params.tech_names || [];
  for (var tn = 0; tn < k; tn++) {
    techNames.push(provided[tn] ? provided[tn] : ("Teknisi " + (tn + 1)));
  }

  var routes = [];
  var distList = [];
  for (var tid = 0; tid < k; tid++) {
    var rPts = rs[tid];
    var rDist = Number(panjangRuteJS(rPts, m).toFixed(2));
    distList.push(rDist);
    var stops = [];
    for (var sIdx = 0; sIdx < rPts.length; sIdx++) {
      var tk = tickets[rPts[sIdx] - 1];
      stops.push({
        seq: sIdx + 1,
        index_1based: rPts[sIdx],
        id_tiket: tk.id_tiket,
        titik_distribusi: tk.titik_distribusi,
        alamat: tk.alamat,
        latitude: tk.latitude,
        longitude: tk.longitude,
        jarak_depot_km: tk.jarak_depot_km,
        maps_url: "https://www.google.com/maps?q=" + tk.latitude.toFixed(6) + "," + tk.longitude.toFixed(6)
      });
    }
    var waLines = [
      "*PENUGASAN RUTE " + techNames[tid].toUpperCase() + "*",
      "Total Tugas: " + stops.length + " tiket | Estimasi Jarak: " + rDist.toFixed(2) + " km",
      ""
    ];
    stops.forEach(function (st) {
      var odpPart = (st.titik_distribusi && st.titik_distribusi !== "-") ? (" (" + st.titik_distribusi + ")") : "";
      waLines.push(
        st.seq + ". *" + st.id_tiket + "*" + odpPart + "\n" +
        "   Alamat: " + st.alamat + "\n" +
        "   Maps: " + st.maps_url
      );
    });
    routes.push({
      tech_id: tid + 1,
      tech_name: techNames[tid],
      distance_km: rDist,
      ticket_count: stops.length,
      wa_message: waLines.join("\n"),
      stops: stops
    });
  }

  var totalKm = Number(distList.reduce(function (a, b) { return a + b; }, 0).toFixed(2));
  var maxKm = Number(Math.max.apply(null, distList).toFixed(2));
  var minKm = Number(Math.min.apply(null, distList).toFixed(2));
  var avgKm = Number((totalKm / k).toFixed(2));
  var bawah = Math.floor(n / k);
  var sisa = n % k;

  return {
    dataset_name: stateBrowser.dataset_name,
    config: {
      n_tickets: n,
      k: k,
      depot: sto,
      quota_label: sisa === 0 ? (bawah + " tiket/teknisi") : (bawah + "–" + (bawah + 1) + " tiket/teknisi")
    },
    summary: {
      total_tickets: n,
      k: k,
      total_km: totalKm,
      max_km: maxKm,
      min_km: minKm,
      avg_km: avgKm,
      runtime_s: Number(((performance.now() - mulai) / 1000).toFixed(2))
    },
    routes: routes
  };
}

function unduhBlob(namaFile, isi, mimeType) {
  var blob = new Blob([isi], { type: mimeType });
  var url = URL.createObjectURL(blob);
  var a = document.createElement("a");
  a.href = url;
  a.download = namaFile;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
}
