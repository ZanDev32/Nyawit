start:
	alembic upgrade head
	python main.py

dashboard-deps:
	cd dashboard && bun install --frozen-lockfile

dashboard-build:
	cd dashboard && VITE_BASE_API=/api/ bun run build -- --outDir 'dist' --assetsDir 'static'

dashboard-dev:
	cd dashboard && VITE_BASE_API=http://0.0.0.0:8000/api/ bun run dev \
		-- --host 0.0.0.0 \
		--base /dashboard \
		--clearScreen false

dashboard-preview:
	cd dashboard && VITE_BASE_API=http://0.0.0.0:8000/api/ bun run preview \
		-- --host 0.0.0.0 \
		--base /dashboard \
		--clearScreen false

dashboard-cleanup:
	rm -rf ./dashboard/node_modules/
