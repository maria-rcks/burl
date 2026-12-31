# Known faults

Where burl is known to differ from curl 8.14.1, apart from what it does [on purpose](guide.md#where-it-differs-on-purpose). None of these leaves a wrong file with exit code 0.

## Seen with broken or hostile servers only

- **HTTP/2, cut off without a goodbye.** curl ends with 55 or 56, depending on whether it was about to send something, and with the words of whichever call noticed. burl ends with 56. curl keeps of a large reply more or less from one run to the next, and burl all that came.
- **HTTP/2, when it depends on the moment.** Whether curl sees a frame that breaks the rules, or the end of the connection, before it is done with a reply can differ from one run to the next. So can the two programs then. After a server asked for HTTP/1.1 and went on in HTTP/2, the words can differ.
- **Trailers of many redirects.** Those of 50 redirects in a row are all held in memory, as in curl: up to 1 GB, if a server sends that much.
- **The size quoted by code 23.** In "Failure writing output to destination, passed N returned M" the two numbers can differ, since they tell how the data happened to arrive. With `2>&1`, a message can come before or after the last 4 KB of a reply that breaks off exactly at the end of such a block.

## Others

- **A date in `Retry-After`** is understood in the form that HTTP asks for, `Sun, 06 Nov 1994 08:49:37 GMT`. After one in another form burl waits as if there were none.
- **Killed in the middle.** A download of more than 1 MB on ext4 can leave up to 8 MB of reserved room with its file, which `ls` doesn't show and `du` does. Writing the file again or removing it frees the room. HTTP/2 data of a frame that hasn't arrived whole isn't in the file yet, up to 16 KB.
- **The size of a broken Brotli reply.** `%{size_download}` counts what arrived, where curl says 0.
- **`.onion` names** are refused as in curl, but the empty progress meter is shown before the message.
