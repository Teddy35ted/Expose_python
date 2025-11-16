import tkinter as tk
from tkinter import ttk
import queue
import threading
import time
import random
import os
import urllib.request
import urllib.parse
from datetime import datetime

# --- 1. Données et Classes de Tâche ---

# Liste d'URLs de fichiers publics légers pour la simulation
SAMPLE_URLS = [
    "https://www.google.com/robots.txt",
    "https://example.com/index.html",

]

DOWNLOAD_FOLDER = "downloads_multithreading"


class DownloadTask:
    """Représente un téléchargement de fichier avec des propriétés d'URL."""

    def __init__(self, task_id, url):
        self.id = task_id
        self.url = url
        # Simule un temps de traitement minimal (même pour les petits fichiers)
        self.simulated_duration = random.uniform(0.1, 0.3)

    def get_local_filename(self):
        """Détermine un nom de fichier local unique."""
        parsed_url = urllib.parse.urlparse(self.url)
        # Utilise le dernier segment du chemin ou un nom par défaut
        filename = parsed_url.path.split('/')[-1]
        if not filename or '.' not in filename:
            filename = f"task_{self.id}_{datetime.now().strftime('%M%S%f')}.html"
        return filename

    def perform_download(self):
        """PERFORME le téléchargement réel du fichier et renvoie le temps écoulé."""

        # 1. Crée le dossier s'il n'existe pas
        os.makedirs(DOWNLOAD_FOLDER, exist_ok=True)
        local_path = os.path.join(DOWNLOAD_FOLDER, self.get_local_filename())

        start_time = time.time()
        error_message = None

        try:
            # Télécharge le fichier depuis l'URL et l'enregistre localement
            urllib.request.urlretrieve(self.url, local_path)

            # Ajout d'une petite attente pour simuler la charge CPU de l'écriture
            time.sleep(self.simulated_duration)

        except Exception as e:
            error_message = f"Erreur: {e.__class__.__name__}"

        end_time = time.time()

        return end_time - start_time, error_message


class WorkerThread(threading.Thread):
    """Un thread pour exécuter la tâche de téléchargement en multithreading."""

    def __init__(self, task, result_queue):
        super().__init__(daemon=True)
        self.task = task
        self.result_queue = result_queue

    def run(self):
        # Exécute la tâche de téléchargement réelle
        task_time, error = self.task.perform_download()

        # Envoie le résultat à la queue pour mise à jour de l'UI
        self.result_queue.put({
            "mode": "multithreading",
            "id": self.task.id,
            "time": task_time,
            "error": error
        })


# --- 2. Interface Utilisateur (Design adapté au Multithreading) ---

class PerformanceComparisonUI:
    def __init__(self, parent):
        self.parent = parent
        self.task_count = tk.IntVar(value=len(SAMPLE_URLS))
        self.cpu_cores = os.cpu_count()

        self.queue = queue.Queue()
        self.tasks = []
        self.sequential_results = {}
        self.multi_results = {}
        self.sequential_final_time = 0.0
        self.multi_final_time = 0.0

        self.setup_ui()
        self.parent.after(100, self.check_queue)

    # --- Configuration de l'Interface (Conception du Modèle) ---

    def setup_ui(self):
        self.parent.title("Supervision de Téléchargements - Multithreading vs Séquentiel")

        # Titre Principal
        ttk.Label(self.parent, text="⚡ Comparaison des Performances: Séquentiel vs Multithreading",
                  font=("Arial", 16, "bold")).pack(pady=10)

        # --- Contrôles ---
        controls_frame = ttk.LabelFrame(self.parent, text="Contrôles ⚙️")
        controls_frame.pack(fill="x", padx=10, pady=5)

        input_frame = ttk.Frame(controls_frame)
        input_frame.pack(pady=5)

        ttk.Label(input_frame, text="Nombre de tâches:").pack(side="left", padx=5)
        self.entry_tasks = ttk.Entry(input_frame, textvariable=self.task_count, width=5, state='readonly')
        self.entry_tasks.pack(side="left", padx=5)

        ttk.Label(input_frame, text=f"({self.cpu_cores} cœurs CPU disponibles)").pack(side="left", padx=10)

        btn_frame = ttk.Frame(controls_frame)
        btn_frame.pack(pady=5)

        self.btn_seq = ttk.Button(btn_frame, text="Démarrer Séquentiel",
                                  command=lambda: self.start_comparison("sequential"))
        self.btn_seq.pack(side="left", padx=10)
        self.btn_multi = ttk.Button(btn_frame, text="Démarrer Multithreading",
                                    command=lambda: self.start_comparison("multithreading"))
        self.btn_multi.pack(side="left", padx=10)
        ttk.Button(btn_frame, text="Arrêter", state="disabled").pack(side="left", padx=10)

        ttk.Separator(self.parent, orient='horizontal').pack(fill='x', padx=10, pady=5)

        # --- Téléchargements (Les deux colonnes) ---
        calc_frame = ttk.Frame(self.parent)
        calc_frame.pack(fill="x", padx=10, pady=10)

        # Sous-section Gauche: Séquentiel
        self.seq_frame = ttk.LabelFrame(calc_frame, text="Téléchargements Séquentiels 🐢")
        self.seq_frame.pack(side="left", fill="both", expand=True, padx=(0, 5))
        self.seq_time_label = ttk.Label(self.seq_frame, text="Temps: 0.00s", font=("Arial", 12, "bold"))
        self.seq_time_label.pack(anchor="w", padx=10, pady=(5, 0))
        self.seq_tasks_canvas = tk.Canvas(self.seq_frame, height=200, bg="white")
        self.seq_tasks_canvas.pack(fill="both", expand=True, padx=10, pady=5)

        # Sous-section Droite: Multithreading
        self.multi_frame = ttk.LabelFrame(calc_frame, text="Téléchargements Multithreading 🚀")
        self.multi_frame.pack(side="right", fill="both", expand=True, padx=(5, 0))
        self.multi_time_label = ttk.Label(self.multi_frame, text="Temps: 0.00s", font=("Arial", 12, "bold"))
        self.multi_time_label.pack(anchor="w", padx=10, pady=(5, 0))
        self.multi_tasks_canvas = tk.Canvas(self.multi_frame, height=200, bg="white")
        self.multi_tasks_canvas.pack(fill="both", expand=True, padx=10, pady=5)

        ttk.Separator(self.parent, orient='horizontal').pack(fill='x', padx=10, pady=5)

        # --- Résultats et Comparaison ---
        results_frame = ttk.LabelFrame(self.parent, text="Résultats et Comparaison 📊")
        results_frame.pack(fill="x", padx=10, pady=10)

        # Tableau (Treeview)
        self.results_tree = ttk.Treeview(results_frame, columns=("time", "completed", "status"), show="headings",
                                         height=2)
        self.results_tree.heading("time", text="Temps total (s)")
        self.results_tree.heading("completed", text="Tâches complétées")
        self.results_tree.heading("status", text="Statut")
        self.results_tree.column("time", width=100, anchor="center")
        self.results_tree.column("completed", width=100, anchor="center")
        self.results_tree.column("status", width=100, anchor="center")
        self.results_tree.pack(side="left", fill="x", expand=True, padx=10, pady=5)

        # Accélération
        accel_frame = ttk.Frame(results_frame)
        accel_frame.pack(side="right", padx=10, pady=5)
        ttk.Label(accel_frame, text="Statistiques").pack(anchor="e")
        self.accel_label = ttk.Label(accel_frame, text="Accélération: N/A", font=("Arial", 14, "bold"),
                                     foreground="green")
        self.accel_label.pack(anchor="e")

        # Initialisation des lignes du tableau
        self.results_tree.insert("", "end", iid="seq", values=("N/A", "0/0", "En attente"), tags=("seq",))
        self.results_tree.insert("", "end", iid="multi", values=("N/A", "0/0", "En attente"), tags=("multi",))

        # Affichage initial des tâches
        self.create_tasks()

    # --- 3. Logique d'Exécution ---

    def create_tasks(self):
        """Crée des tâches de téléchargement basées sur les URLs."""
        self.tasks = [DownloadTask(i + 1, url) for i, url in enumerate(SAMPLE_URLS)]
        self.total_tasks = len(self.tasks)
        self.draw_initial_tasks_ui()
        self.sequential_results = {}
        self.multi_results = {}

    def draw_initial_tasks_ui(self):
        """Dessine les barres 'En attente' pour les deux modes."""
        self.seq_tasks_canvas.delete("all")
        self.multi_tasks_canvas.delete("all")

        if self.total_tasks == 0: return

        bar_height = max(15, (180 / self.total_tasks) - 5)
        y_offset = 5

        for i in range(self.total_tasks):
            y_pos = y_offset + i * (bar_height + 5)
            # Séquentiel
            self.seq_tasks_canvas.create_text(5, y_pos + bar_height / 2, anchor="w", text=f"Tâche {i + 1}: En attente",
                                              tags=f"label_seq_{i + 1}")
            self.seq_tasks_canvas.create_rectangle(120, y_pos, 280, y_pos + bar_height, outline="gray",
                                                   tags=f"seq_{i + 1}")
            # Multithreading
            self.multi_tasks_canvas.create_text(5, y_pos + bar_height / 2, anchor="w",
                                                text=f"Tâche {i + 1}: En attente", tags=f"label_multi_{i + 1}")
            self.multi_tasks_canvas.create_rectangle(120, y_pos, 280, y_pos + bar_height, outline="gray",
                                                     tags=f"multi_{i + 1}")

    def start_comparison(self, mode):
        """Démarre le mode d'exécution et désactive les boutons."""
        self.create_tasks()
        self.start_time = time.time()
        self.update_summary_table(mode, 0.0, 0, "En cours")

        self.btn_seq.config(state="disabled")
        self.btn_multi.config(state="disabled")

        if mode == "sequential":
            threading.Thread(target=self.run_sequential, daemon=True).start()
        elif mode == "multithreading":
            threading.Thread(target=self.run_multithreading, daemon=True).start()

    def run_sequential(self):
        """Exécute les téléchargements séquentiellement."""
        completed = 0
        for task in self.tasks:
            elapsed_time, error = task.perform_download()  # Exécution directe
            completed += 1

            self.queue.put({
                "mode": "sequential",
                "id": task.id,
                "time": elapsed_time,
                "error": error
            })

            self.update_summary_table("sequential", time.time() - self.start_time, completed, "En cours")

        self.sequential_final_time = time.time() - self.start_time
        self.update_summary_table("sequential", self.sequential_final_time, self.total_tasks, "Terminé ✓")
        self.btn_seq.config(state="normal")
        self.btn_multi.config(state="normal")

    def run_multithreading(self):
        """Exécute les téléchargements en utilisant un thread par tâche."""
        threads = []
        for task in self.tasks:
            thread = WorkerThread(task, self.queue)
            threads.append(thread)
            thread.start()

        for thread in threads:
            thread.join()

        self.multi_final_time = time.time() - self.start_time
        self.update_summary_table("multithreading", self.multi_final_time, self.total_tasks, "Terminé ✓")
        self.btn_seq.config(state="normal")
        self.btn_multi.config(state="normal")

    # --- 4. Logique de Mise à Jour de l'UI (Via Queue) ---

    def check_queue(self):
        """Vérifie la queue pour les résultats des threads et met à jour l'UI."""
        try:
            while True:
                res = self.queue.get_nowait()
                mode = res["mode"]
                task_id = res["id"]
                task_time = res["time"]
                error = res["error"]

                # Choisir le mode et la couleur
                if mode == "sequential":
                    self.sequential_results[task_id] = task_time
                    canvas = self.seq_tasks_canvas
                    fill_color = "#d0f0c0"  # Vert pâle (succès)

                elif mode == "multithreading":
                    self.multi_results[task_id] = task_time
                    canvas = self.multi_tasks_canvas
                    fill_color = "#c0d0f0"  # Bleu pâle (succès)

                # Gestion des erreurs
                if error:
                    fill_color = "#f0c0c0"  # Rouge pâle (erreur)
                    task_text = f"Tâche {task_id}: {error}"
                else:
                    task_text = f"Tâche {task_id}: Terminé ({task_time:.2f}s)"

                # Mise à jour graphique de la barre et du texte
                canvas.itemconfigure(f"{mode[:5]}_{task_id}", fill=fill_color)
                canvas.itemconfigure(f"label_{mode[:5]}_{task_id}", text=task_text)

                # Mise à jour des temps et du tableau
                current_time = time.time() - self.start_time
                completed = len(self.sequential_results) if mode == "sequential" else len(self.multi_results)
                self.update_time_labels(mode, current_time)
                self.update_summary_table(mode, current_time, completed,
                                          "En cours" if completed < self.total_tasks else "Terminé ✓")

        except queue.Empty:
            pass

        self.parent.after(100, self.check_queue)

    def update_time_labels(self, mode, total_time):
        """Met à jour le label de temps total dans la colonne."""
        if mode == "sequential":
            self.seq_time_label.config(text=f"Temps: {total_time:.2f}s")
        else:  # multithreading
            self.multi_time_label.config(text=f"Temps: {total_time:.2f}s")

    def update_summary_table(self, mode, total_time, completed_count, status):
        """Met à jour le tableau récapitulatif et l'accélération."""

        iid = "seq" if mode == "sequential" else "multi"

        self.results_tree.item(iid, values=(f"{total_time:.2f}", f"{completed_count}/{self.total_tasks}", status))

        if completed_count == self.total_tasks and status == "Terminé ✓":
            if mode == "sequential":
                self.sequential_final_time = total_time
            else:  # multithreading
                self.multi_final_time = total_time

        # Calcul de l'Accélération si les deux modes sont terminés
        if self.sequential_final_time > 0 and self.multi_final_time > 0:
            speedup = self.sequential_final_time / self.multi_final_time
            self.accel_label.config(text=f"Accélération: {speedup:.2f}x")


if __name__ == "__main__":
    root = tk.Tk()
    style = ttk.Style()
    style.theme_use('clam')

    app = PerformanceComparisonUI(root)
    root.mainloop()