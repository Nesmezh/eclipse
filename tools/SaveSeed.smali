.class public final Lcom/eclipse/seed/SaveSeed;
.super Ljava/lang/Object;

.method public static seed(Landroid/content/Context;)V
    .locals 8
    :try_start
    const/4 v0, 0x0
    invoke-virtual {p0, v0}, Landroid/content/Context;->getExternalFilesDir(Ljava/lang/String;)Ljava/io/File;
    move-result-object v0
    if-eqz v0, :done
    new-instance v1, Ljava/io/File;
    const-string v2, "userdata"
    invoke-direct {v1, v0, v2}, Ljava/io/File;-><init>(Ljava/io/File;Ljava/lang/String;)V
    new-instance v2, Ljava/io/File;
    const-string v3, "users.xml"
    invoke-direct {v2, v1, v3}, Ljava/io/File;-><init>(Ljava/io/File;Ljava/lang/String;)V
    invoke-virtual {v2}, Ljava/io/File;->exists()Z
    move-result v3
    if-nez v3, :done
    invoke-virtual {v1}, Ljava/io/File;->exists()Z
    move-result v3
    if-eqz v3, :create
    invoke-virtual {v1}, Ljava/io/File;->list()[Ljava/lang/String;
    move-result-object v3
    if-eqz v3, :done
    array-length v3, v3
    if-nez v3, :done
    :create
    invoke-virtual {v1}, Ljava/io/File;->mkdirs()Z
    invoke-virtual {p0}, Landroid/content/Context;->getAssets()Landroid/content/res/AssetManager;
    move-result-object v3
    const-string v4, "userdata/users.xml"
    invoke-virtual {v3, v4}, Landroid/content/res/AssetManager;->open(Ljava/lang/String;)Ljava/io/InputStream;
    move-result-object v3
    new-instance v4, Ljava/io/File;
    const-string v5, ".eclipse-seed.tmp"
    invoke-direct {v4, v1, v5}, Ljava/io/File;-><init>(Ljava/io/File;Ljava/lang/String;)V
    new-instance v5, Ljava/io/FileOutputStream;
    invoke-direct {v5, v4}, Ljava/io/FileOutputStream;-><init>(Ljava/io/File;)V
    const/16 v6, 0x2000
    new-array v6, v6, [B
    :loop
    invoke-virtual {v3, v6}, Ljava/io/InputStream;->read([B)I
    move-result v7
    if-lez v7, :finish
    const/4 v0, 0x0
    invoke-virtual {v5, v6, v0, v7}, Ljava/io/FileOutputStream;->write([BII)V
    goto :loop
    :finish
    invoke-virtual {v5}, Ljava/io/FileOutputStream;->close()V
    invoke-virtual {v3}, Ljava/io/InputStream;->close()V
    invoke-virtual {v2}, Ljava/io/File;->exists()Z
    move-result v7
    if-nez v7, :cleanup
    invoke-virtual {v4, v2}, Ljava/io/File;->renameTo(Ljava/io/File;)Z
    move-result v7
    if-nez v7, :done
    :cleanup
    invoke-virtual {v4}, Ljava/io/File;->delete()Z
    :try_end
    .catch Ljava/lang/Exception; {:try_start .. :try_end} :failed
    :done
    return-void
    :failed
    move-exception v0
    const-string v1, "EclipseSaveSeed"
    const-string v2, "Unable to initialize bundled save"
    invoke-static {v1, v2, v0}, Landroid/util/Log;->w(Ljava/lang/String;Ljava/lang/String;Ljava/lang/Throwable;)I
    return-void
.end method
