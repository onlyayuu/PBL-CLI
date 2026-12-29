import datastore as ds
import ui
import datetime
import csv
import os

HARGA_PER_KG = 4500


ds.siapkan_tabel(
    "transaksi",
    ["id", "nama", "no_hp", "berat", "total_biaya", "tanggal", "status"]
)


def input_transaksi():
    """User Story 1 & BPMN 1:
    Sebagai pemilik usaha laundry, saya ingin mencatat transaksi pelanggan
    dengan lebih cepat dan akurat tanpa menulis manual.

    IPO
      Input   : nama, no_hp, berat (kg), konfirmasi bayar awal (y/n)
      Proses  : hitung total_biaya = berat * 4500 -> tentukan status pembayaran
      Output  : nota transaksi & status pembayaran
      Storage : tabel transaksi (baris baru dengan id otomatis)
      Control : berat harus angka > 0; input teks tidak boleh kosong
    """
    ui.judul("INPUT TRANSAKSI PELANGGAN")

    nama = ui.input_teks("Nama pelanggan")
    no_hp = ui.input_teks("No HP")

    while True:
        berat_teks = ui.input_teks("Berat cucian (kg)")
        berat = ds.ke_angka(berat_teks, -1)
        if berat > 0:
            break
        ui.galat("Berat harus berupa angka lebih dari 0.")

    total_biaya = int(round(berat * HARGA_PER_KG))
    hari_ini = datetime.date.today().isoformat()

    if ui.konfirmasi("Bayar di awal?"):
        ui.info("Pemilik Laundry menerima pembayaran.")
        status = "Lunas (Bayar Awal)"
    else:
        ui.info("Sistem memproses tagihan.")
        status = "Belum Lunas (Tagihan)"

    baris = ds.tambah("transaksi", {
        "nama": nama,
        "no_hp": no_hp,
        "berat": str(berat),
        "total_biaya": str(total_biaya),
        "tanggal": hari_ini,
        "status": status,
    })

    ui.sukses(f"Transaksi tersimpan dengan ID {baris['id']}.")
    ui.tampilkan_rincian({
        "Tanggal": baris["tanggal"],
        "ID Pelanggan": baris["id"],
        "Nama": baris["nama"],
        "No HP": baris["no_hp"],
        "Berat": f"{baris['berat']} kg",
        "Total Biaya": ui.rupiah(baris["total_biaya"]),
        "Status": baris["status"],
    }, judul_rincian="NOTA TRANSAKSI")


def cari_dan_update_pelanggan():
    """User Story 2 & BPMN 2:
    Sebagai pemilik usaha laundry, saya ingin menyimpan dan mencari data
    pelanggan secara digital serta memperbarui status pembayarannya.

    IPO
      Input   : kata kunci langsung (ID / Nama / No HP), opsi update status
      Proses  : cari di kolom id/nama/no_hp -> tampilkan -> ubah status bila perlu
      Output  : tabel data pelanggan / pesan data tidak tersedia
      Storage : tabel transaksi (kolom status diperbarui)
      Control : database kosong; data tidak ditemukan -> ulangi pencarian
    """
    ui.judul("MENU PELANGGAN (CARI & UPDATE DATA)")

    if not ds.semua("transaksi"):
        ui.info("Belum ada data transaksi.")
        return

    while True:
        kata = ui.input_teks("Cari (ID / Nama / No HP)")

        hasil = []
        id_terlihat = set()

        cocok_id = ds.ambil("transaksi", kata)
        if cocok_id:
            hasil.append(cocok_id)
            id_terlihat.add(cocok_id["id"])

        for kolom in ("nama", "no_hp"):
            for baris in ds.cari("transaksi", kolom, kata):
                if baris["id"] not in id_terlihat:
                    hasil.append(baris)
                    id_terlihat.add(baris["id"])

        if hasil:
            ui.tampilkan_tabel(
                hasil,
                ["id", "tanggal", "nama", "no_hp", "berat", "total_biaya", "status"],
                judul_tabel="Data Pelanggan Ditemukan"
            )
            break

        ui.galat("Data tidak tersedia.")
        if not ui.konfirmasi("Cari lagi?"):
            return

    if ui.konfirmasi("Update status pembayaran?"):
        id_pilih = hasil[0]["id"] if len(hasil) == 1 else str(ui.input_angka("Masukkan ID yang diubah"))
        data_pilih = ds.ambil("transaksi", id_pilih)
        if data_pilih is None:
            ui.galat(f"ID {id_pilih} tidak ditemukan.")
            return

        pilihan_status = ui.input_pilihan(
            "Pilih status baru (1=Lunas, 2=Belum Lunas)",
            ["1", "2"]
        )
        status_baru = "Lunas" if pilihan_status == "1" else "Belum Lunas (Tagihan)"
        ds.ubah("transaksi", id_pilih, {"status": status_baru})
        ui.sukses(f"Status ID {id_pilih} diperbarui menjadi: {status_baru}.")


def rekap_penjualan():
    """User Story 3 & BPMN 3:
    Sebagai pemilik usaha laundry, saya ingin melihat laporan rekapitulasi
    penjualan (harian, mingguan, bulanan) dan total pendapatan otomatis.

    IPO
      Input   : pilihan periode (hari/minggu/bulan), konfirmasi ekspor CSV
      Proses  : saring transaksi sesuai periode -> hitung total berat, lunas, tagihan
      Output  : tabel transaksi, ringkasan total, file CSV (opsional)
      Storage : membaca tabel transaksi; menulis file rekap_*.csv bila diekspor
      Control : data kosong pada periode -> tampilkan pesan info
    """
    ui.judul("REKAPITULASI PENJUALAN")
    semua_data = ds.semua("transaksi")
    if not semua_data:
        ui.info("Belum ada data transaksi.")
        return

    periode = ui.input_pilihan("Filter periode", ["hari", "minggu", "bulan"])
    hari_ini = datetime.date.today()

    hasil_filter = []
    total_berat = 0.0
    total_pendapatan = 0
    total_tagihan = 0
    jumlah_lunas = 0

    for t in semua_data:
        tgl = datetime.date.fromisoformat(t["tanggal"])
        cocok = False
        if periode == "hari":
            cocok = (tgl == hari_ini)
        elif periode == "minggu":
            cocok = ((hari_ini - tgl).days < 7)
        elif periode == "bulan":
            cocok = (tgl.month == hari_ini.month and tgl.year == hari_ini.year)

        if cocok:
            hasil_filter.append(t)
            total_berat += ds.ke_angka(t["berat"], 0)
            biaya = ds.ke_angka(t["total_biaya"], 0)
            if t["status"] in ("Lunas (Bayar Awal)", "Lunas"):
                jumlah_lunas += 1
                total_pendapatan += biaya
            else:
                total_tagihan += biaya

    if not hasil_filter:
        ui.info(f"Belum ada transaksi untuk periode {periode}.")
        return

    ui.tampilkan_tabel(
        hasil_filter,
        ["id", "tanggal", "nama", "berat", "total_biaya", "status"],
        judul_tabel=f"Laporan Rekapitulasi ({periode})"
    )
    print(f"\n  Total Pelanggan / Transaksi : {len(hasil_filter)}")
    print(f"  Transaksi Sudah Lunas       : {jumlah_lunas}")
    print(f"  Total Berat                 : {total_berat} kg")
    print(f"  Total Pendapatan (Lunas)    : {ui.rupiah(total_pendapatan)}")
    print(f"  Total Tagihan (Belum Lunas) : {ui.rupiah(total_tagihan)}")

    if ui.konfirmasi("Ekspor laporan ini ke CSV?"):
        os.makedirs(ds.FOLDER_DATA, exist_ok=True)
        nama_file = f"rekap_{periode}_{hari_ini.isoformat()}.csv"
        path_file = os.path.join(ds.FOLDER_DATA, nama_file)
        with open(path_file, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["ID", "Tanggal", "Nama", "No HP", "Berat (kg)", "Total Biaya (Rp)", "Status"])
            for item in hasil_filter:
                writer.writerow([
                    item["id"], item["tanggal"], item["nama"],
                    item["no_hp"], item["berat"], item["total_biaya"], item["status"]
                ])
            writer.writerow([])
            writer.writerow(["Total Transaksi", len(hasil_filter)])
            writer.writerow(["Transaksi Lunas", jumlah_lunas])
            writer.writerow(["Total Berat (kg)", total_berat])
            writer.writerow(["Total Pendapatan (Rp)", total_pendapatan])
            writer.writerow(["Total Tagihan (Rp)", total_tagihan])
        ui.sukses(f"Laporan diekspor ke: {path_file}")



# ===========================================================================
# 3. MENU
# ===========================================================================

def susun_menu():
    menu = {}
    menu["Input Transaksi Pelanggan (BPMN 1)"] = input_transaksi
    menu["Menu Pelanggan / Cari & Update (BPMN 2)"] = cari_dan_update_pelanggan
    menu["Rekapitulasi Penjualan (BPMN 3)"] = rekap_penjualan
    return menu


def main():
    ui.jalankan_menu("SISTEM INFORMASI LAUNDRY", susun_menu())


if __name__ == "__main__":
    main()
