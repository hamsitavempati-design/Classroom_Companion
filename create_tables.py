from core.database import engine, Base
import models.schemas  # ensure models are imported so they register with Base

if __name__ == '__main__':
    print('Creating database tables (if missing)...')
    Base.metadata.create_all(bind=engine)
    print('Done.')
