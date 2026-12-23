{ tdf }:
tdf.overrideAttrs (old: {
  patches = (old.patches or [ ]) ++ [ ./tdf-page-turn.patch ];
})
