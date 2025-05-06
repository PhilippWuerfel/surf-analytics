from fastapi import FastAPI

app = FastAPI()


@app.get("/users/me")
async def read_user_me():
    return {"user_id": "the current user"}


# TODO's
# create model for stormglas data
# retrieve stormglas data
# create model for surfspot data
# connect stormglas data to SurfSpot
# save stormglas data to database
# retrieve stormglas data from database
