package com.healthprofiler;

import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.ResourceHandlerRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

/**
 * Serves the photographic assets in the project-root {@code assets/} folder at
 * {@code /assets/**}, alongside the existing {@code frontend/} static directory.
 */
@Configuration
public class WebAssetsConfig implements WebMvcConfigurer {

    @Override
    public void addResourceHandlers(ResourceHandlerRegistry registry) {
        registry.addResourceHandler("/assets/**")
                .addResourceLocations("file:frontend/assets/", "file:assets/", "classpath:/static/assets/")
                .setCachePeriod(3600);
    }
}
