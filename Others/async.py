
import asyncio
import aiohttp
import os

class AsyncDownloader:
    def __init__(self, progress_queue):
        """
        progress_queue : queue.Queue que Tkinter va lire
        """
        self.progress_queue = progress_queue

    async def download_file(self, session, url, destination):
        """Télécharge un fichier en envoyant des messages à Tkinter."""
        try:
            async with session.get(url) as resp:
                resp.raise_for_status()

                total = int(resp.headers.get("Content-Length", 0))
                downloaded = 0

                with open(destination, "wb") as f:
                    async for chunk in resp.content.iter_chunked(1024):
                        f.write(chunk)
                        downloaded += len(chunk)

                        self.progress_queue.put({
                            "url": url,
                            "downloaded": downloaded,
                            "total": total
                        })

            self.progress_queue.put({
                "url": url,
                "done": True,
                "path": destination
            })

        except Exception as e:
            self.progress_queue.put({
                "url": url,
                "error": str(e)
            })

    async def download_all(self, url_list, download_folder):
        """Télécharge plusieurs fichiers en parallèle."""
        async with aiohttp.ClientSession() as session:
            tasks = []
            for url in url_list:
                filename = os.path.basename(url)
                filepath = os.path.join(download_folder, filename)

                tasks.append(asyncio.create_task(
                    self.download_file(session, url, filepath)
                ))

            await asyncio.gather(*tasks)
