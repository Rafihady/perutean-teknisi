import csv
import io
import os
from typing import List, Optional

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import routing_engine as engine

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SAMPLE_CSV = os.path.join(BASE_DIR, "sample_tickets_dummy.csv")
STATIC_DIR = os.path.join(BASE_DIR, "static")

app = FastAPI(
    title="Web Pembagian Tugas & Perutean Teknisi STO Cicadas",
    version="1.0.0",
)

# simpan data tiket aktif selama server berjalan
data_aktif = {
    "nama_dataset": "Data Simulasi Bandung (15 Tiket)",
    "depot": list(engine.KOORDINAT_STO_DEFAULT),
    "df": engine.baca_file_tiket(csv_path=SAMPLE_CSV),
    "hasil_terakhir": None,
}


class FormTiketManual(BaseModel):
    id_tiket: str = ""
    titik_distribusi: str = "-"
    alamat: str = "-"
    latitude: float
    longitude: float


class FormInputMassal(BaseModel):
    raw_text: str


class FormBuatRute(BaseModel):
    k: int = Field(default=5, ge=1, le=10)
    depot_lat: float = Field(default=-6.9140)
    depot_lon: float = Field(default=107.6550)
    tech_names: Optional[List[str]] = None


@app.get("/")
def halaman_utama():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


@app.get("/health")
def cek_server():
    return {"status": "ok", "tickets_loaded": len(data_aktif["df"])}


@app.get("/api/tickets")
def ambil_daftar_tiket(depot_lat: float = -6.9140, depot_lon: float = 107.6550):
    data_aktif["depot"] = [depot_lat, depot_lon]
    ringkas = engine.ringkasan_tiket(data_aktif["df"], data_aktif["depot"])
    ringkas["dataset_name"] = data_aktif["nama_dataset"]
    return ringkas


@app.post("/api/tickets/add")
def tambah_tiket_manual(req: FormTiketManual):
    try:
        data_aktif["df"] = engine.tambah_tiket(
            data_aktif["df"],
            latitude=req.latitude,
            longitude=req.longitude,
            id_tiket=req.id_tiket,
            titik_distribusi=req.titik_distribusi,
            alamat=req.alamat,
            depot=data_aktif["depot"],
        )
    except Exception as err:
        raise HTTPException(status_code=400, detail=str(err))

    if data_aktif["nama_dataset"].startswith("Daftar Kosong"):
        data_aktif["nama_dataset"] = "Input Manual Koorlap"
    data_aktif["hasil_terakhir"] = None

    ringkas = engine.ringkasan_tiket(data_aktif["df"], data_aktif["depot"])
    ringkas["dataset_name"] = data_aktif["nama_dataset"]
    return ringkas


@app.post("/api/tickets/bulk")
def tambah_tiket_massal(req: FormInputMassal):
    try:
        df_baru, jumlah = engine.parse_input_massal(
            data_aktif["df"], req.raw_text, depot=data_aktif["depot"]
        )
    except Exception as err:
        raise HTTPException(status_code=400, detail=str(err))

    data_aktif["df"] = df_baru
    if data_aktif["nama_dataset"].startswith("Daftar Kosong"):
        data_aktif["nama_dataset"] = "Input Manual / Massal Koorlap"
    data_aktif["hasil_terakhir"] = None

    ringkas = engine.ringkasan_tiket(data_aktif["df"], data_aktif["depot"])
    ringkas["dataset_name"] = data_aktif["nama_dataset"]
    ringkas["added_count"] = jumlah
    return ringkas


@app.delete("/api/tickets/{index_1based}")
def hapus_satu_tiket(index_1based: int):
    try:
        data_aktif["df"] = engine.hapus_tiket(
            data_aktif["df"], index_1based, depot=data_aktif["depot"]
        )
    except Exception as err:
        raise HTTPException(status_code=404, detail=str(err))

    data_aktif["hasil_terakhir"] = None
    ringkas = engine.ringkasan_tiket(data_aktif["df"], data_aktif["depot"])
    ringkas["dataset_name"] = data_aktif["nama_dataset"]
    return ringkas


@app.post("/api/tickets/clear")
def kosongkan_tiket():
    data_aktif["df"] = engine.tabel_kosong()
    data_aktif["nama_dataset"] = "Daftar Kosong (Siap Input Manual)"
    data_aktif["hasil_terakhir"] = None
    ringkas = engine.ringkasan_tiket(data_aktif["df"], data_aktif["depot"])
    ringkas["dataset_name"] = data_aktif["nama_dataset"]
    return ringkas


@app.post("/api/tickets/upload")
async def unggah_file_tiket(file: UploadFile = File(...)):
    isi = await file.read()
    try:
        df = engine.baca_file_tiket(raw_bytes=isi, filename=file.filename or "upload.csv")
    except Exception as err:
        raise HTTPException(status_code=400, detail=f"Gagal membaca file: {err}")

    data_aktif["df"] = df
    data_aktif["nama_dataset"] = file.filename or "File Unggahan"
    data_aktif["hasil_terakhir"] = None

    ringkas = engine.ringkasan_tiket(data_aktif["df"], data_aktif["depot"])
    ringkas["dataset_name"] = data_aktif["nama_dataset"]
    return ringkas


@app.post("/api/tickets/load-sample")
def muat_contoh_tiket():
    data_aktif["df"] = engine.baca_file_tiket(csv_path=SAMPLE_CSV)
    data_aktif["nama_dataset"] = "Data Simulasi Bandung (15 Tiket)"
    data_aktif["hasil_terakhir"] = None
    ringkas = engine.ringkasan_tiket(data_aktif["df"], data_aktif["depot"])
    ringkas["dataset_name"] = data_aktif["nama_dataset"]
    return ringkas


@app.post("/api/route")
def proses_perutean(req: FormBuatRute):
    data_aktif["depot"] = [req.depot_lat, req.depot_lon]
    try:
        hasil = engine.buat_rute_teknisi(
            data_aktif["df"],
            k=req.k,
            depot=data_aktif["depot"],
            tech_names=req.tech_names,
        )
    except Exception as err:
        raise HTTPException(status_code=400, detail=str(err))

    hasil["dataset_name"] = data_aktif["nama_dataset"]
    data_aktif["hasil_terakhir"] = hasil
    return hasil


@app.get("/api/export/csv")
def ekspor_csv(tech_id: Optional[int] = Query(default=None)):
    hasil = data_aktif.get("hasil_terakhir")
    if not hasil:
        hasil = engine.buat_rute_teknisi(
            data_aktif["df"],
            k=min(5, max(1, len(data_aktif["df"]))),
            depot=data_aktif["depot"],
        )
        data_aktif["hasil_terakhir"] = hasil

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "Teknisi",
        "Total_Jarak_Teknisi_km",
        "Urutan_Kunjungan",
        "ID_Tiket",
        "ODP",
        "Alamat",
        "Latitude",
        "Longitude",
        "Jarak_STO_km",
        "Google_Maps",
    ])
    for rute in hasil["routes"]:
        if tech_id is not None and rute["tech_id"] != tech_id:
            continue
        for stop in rute["stops"]:
            writer.writerow([
                rute["tech_name"],
                rute["distance_km"],
                stop["seq"],
                stop["id_tiket"],
                stop["titik_distribusi"],
                stop["alamat"],
                stop["latitude"],
                stop["longitude"],
                stop["jarak_depot_km"],
                stop["maps_url"],
            ])

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="jadwal_rute_teknisi.csv"'},
    )


@app.get("/api/export/json")
def ekspor_json(tech_id: Optional[int] = Query(default=None)):
    hasil = data_aktif.get("hasil_terakhir")
    if not hasil:
        hasil = engine.buat_rute_teknisi(
            data_aktif["df"],
            k=min(5, max(1, len(data_aktif["df"]))),
            depot=data_aktif["depot"],
        )
        data_aktif["hasil_terakhir"] = hasil

    routes = hasil["routes"]
    if tech_id is not None:
        routes = [r for r in routes if r["tech_id"] == tech_id]

    payload = {
        "dataset": data_aktif["nama_dataset"],
        "config": hasil["config"],
        "summary": hasil["summary"],
        "routes": routes,
    }
    return JSONResponse(
        content=payload,
        headers={"Content-Disposition": 'attachment; filename="jadwal_rute_teknisi.json"'},
    )


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
