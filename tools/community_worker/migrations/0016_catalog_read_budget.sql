-- Match the gallery's filter/sort order so LIMIT stops before scanning the catalogue.
CREATE INDEX artworks_catalog_featured_idx
  ON artworks(status, featured, published_at DESC, id DESC);
CREATE INDEX artworks_catalog_new_idx
  ON artworks(status, published_at DESC, id DESC);
CREATE INDEX artworks_catalog_votes_idx
  ON artworks(status, vote_score DESC, published_at DESC, id DESC);
CREATE INDEX artworks_category_new_idx
  ON artworks(status, category, published_at DESC, id DESC);
CREATE INDEX artworks_catalog_downloads_idx
  ON artworks(status, download_count DESC, favorite_count DESC, published_at DESC);

-- Every gallery card counts its creator's followers; the existing PK starts with follower_id.
CREATE INDEX follows_creator_idx ON follows(creator_id);
