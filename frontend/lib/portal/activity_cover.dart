import 'package:flutter/material.dart';

Uri? coverUri(Object? value) {
  final text = (value?.toString() ?? '').trim();
  if (RegExp(r'\s').hasMatch(text)) return null;
  final uri = Uri.tryParse(text);
  return uri != null && const {'http', 'https'}.contains(uri.scheme) && uri.hasAuthority &&
          uri.host.isNotEmpty && uri.userInfo.isEmpty
      ? uri
      : null;
}

class ActivityCover extends StatelessWidget {
  const ActivityCover({this.url, this.ratio = 16 / 9});

  final Object? url;
  final double ratio;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final uri = coverUri(url);
    final placeholder = ColoredBox(
      color: theme.colorScheme.surfaceContainerHighest,
      child: Center(
        child: Icon(Icons.image_outlined, size: 38,
            color: theme.colorScheme.onSurfaceVariant),
      ),
    );

    return AspectRatio(
      aspectRatio: ratio,
      child: uri == null
          ? placeholder
          : Image.network(uri.toString(), fit: BoxFit.cover,
              errorBuilder: (_, error, stackTrace) => placeholder),
    );
  }
}
